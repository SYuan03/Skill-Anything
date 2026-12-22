# -*- coding: utf-8 -*-
"""Skill-Anything CLI — build study packs from source material and optionally export AI skills."""

import json
from pathlib import Path
from typing import Optional

import typer
from rich import print as rprint
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table
from rich.tree import Tree

from skill_anything import __version__
from skill_anything.engine import Engine
from skill_anything.exporters.skill_exporter import SkillExporter
from skill_anything.linting import SkillLinter
from skill_anything.models import SkillPack, slugify
from skill_anything.validation import audit_pack

app = typer.Typer(
    name="skill-anything",
    help=(
        "Skill-Anything: turn source material into study packs, offline sites, "
        "Anki decks, and SKILL.md exports"
    ),
    add_completion=False,
    no_args_is_help=True,
    rich_markup_mode="rich",
)
console = Console()

_BANNER = r"""[bold cyan]
  ____  _    _ _ _        _                _   _     _
 / ___|| | _(_) | |      / \   _ __  _   _| |_| |__ (_)_ __   __ _
 \___ \| |/ / | | |___  / _ \ | '_ \| | | | __| '_ \| | '_ \ / _` |
  ___) |   <| | | |___ / ___ \| | | | |_| | |_| | | | | | | | (_| |
 |____/|_|\_\_|_|_|   /_/   \_\_| |_|\__, |\__|_| |_|_|_| |_|\__, |
                                      |___/                    |___/
[/bold cyan]
[dim]Any Source -> Learn -> Share -> Reuse — v{version}[/dim]
"""


def _show_banner() -> None:
    console.print(_BANNER.format(version=__version__))


def _make_engine(
    output: str, concurrency: int, no_cache: bool, language: str = "auto"
) -> Engine:
    """Build an engine whose cache follows the selected output directory."""
    return Engine(
        concurrency=concurrency,
        cache_enabled=not no_cache,
        cache_dir=Path(output) / ".skill-anything",
        language=language,
    )


def _handle_error(e: Exception) -> None:
    """Print a user-friendly error message and exit."""
    error_type = type(e).__name__
    console.print(f"\n[bold red]Error:[/bold red] {error_type}: {e}")
    console.print("[dim]Run with PYTHONUNBUFFERED=1 for full traceback.[/dim]")
    raise typer.Exit(1)


def _show_result(pack: SkillPack, output_dir: Path, *, format: str = "study") -> None:
    format = "web" if format == "portal" else format.lower()
    console.print()
    summary_text = f"{pack.summary[:150]}..." if len(pack.summary) > 150 else pack.summary
    console.print(
        Panel(
            f"[bold green]Pack generated successfully![/bold green]\n\n"
            f"[bold]{pack.title}[/bold]\n"
            f"[dim]{summary_text}[/dim]",
            title="Skill-Anything",
            border_style="cyan",
        )
    )

    stats = pack.stats
    table = Table(title="Generated Content", border_style="cyan")
    table.add_column("Category", style="bold")
    table.add_column("Count", justify="right", style="cyan")
    table.add_column("Description", style="dim")

    stat_labels = [
        ("key_concepts", "Key Concepts", "Core knowledge points"),
        ("glossary", "Glossary", "Terms and definitions"),
        ("timeline", "Outline", "Content structure"),
        ("quiz_questions", "Quiz Questions", "MCQ / T-F / Scenario / Comparison / ..."),
        ("flashcards", "Flashcards", "Spaced repetition cards"),
        ("exercises", "Exercises", "Hands-on practice tasks"),
        ("takeaways", "Takeaways", "Actionable next steps"),
    ]
    for key, label, desc in stat_labels:
        count = stats.get(key, 0)
        if count > 0:
            table.add_row(label, str(count), desc)

    table.add_row("Detailed Notes", "Y" if pack.detailed_notes else "-", "Structured study notes")
    table.add_row("Cheat Sheet", "Y" if pack.cheat_sheet else "-", "One-page quick reference")
    table.add_row("Learning Path", "Y" if pack.learning_path else "-", "Prerequisites + next steps + resources")
    grounding = pack.metadata.get("grounding", {})
    if grounding:
        cited = grounding.get("cited_interactive_items", 0)
        total = grounding.get("interactive_items", 0)
        table.add_row("Source Evidence", f"{cited}/{total}", "Verified citations on learning items")
    usage = pack.metadata.get("usage", {})
    if isinstance(usage, dict) and usage.get("calls", 0) > 0:
        prompt_t = int(usage.get("prompt_tokens", 0))
        comp_t = int(usage.get("completion_tokens", 0))
        cached_t = int(usage.get("cached_tokens", 0))
        reasoning_t = int(usage.get("reasoning_tokens", 0))
        extras: list[str] = []
        if reasoning_t:
            extras.append(f"{reasoning_t:,} reasoning")
        if cached_t:
            extras.append(f"{cached_t:,} cached")
        extra_note = f" ({', '.join(extras)})" if extras else ""
        table.add_row(
            "LLM Usage",
            f"{usage['calls']} calls",
            f"{prompt_t:,} in / {comp_t:,} out tokens{extra_note}",
        )
    console.print(table)

    generation = pack.metadata.get("generation", {})
    fallback_stages = [
        name
        for name, details in generation.items()
        if isinstance(details, dict) and str(details.get("mode", "")).startswith("offline")
    ]
    if fallback_stages:
        console.print(
            Panel(
                "No usable LLM result was available for: "
                + ", ".join(fallback_stages)
                + ". These sections use conservative extractive fallback content; "
                "review them before publishing.",
                title="Quality notice",
                border_style="yellow",
            )
        )

    slug = slugify(pack.title)
    tree = Tree(f"[bold]{output_dir}[/bold]")

    if format in ("study", "all"):
        tree.add(f"[green]{slug}.yaml[/green]  <- structured pack data (use with quiz/review/info)")
        tree.add(f"[green]{slug}.md[/green]    <- study guide (read directly)")
        if (output_dir / f"{slug}-concept-map.png").exists():
            tree.add(f"[green]{slug}-concept-map.png[/green]  <- visual concept map")

    if format in ("skill", "all"):
        skill_tree = tree.add(f"[cyan]{slug}/[/cyan]  <- agent-ready SKILL.md export")
        skill_dir = output_dir / slug
        if skill_dir.exists():
            skill_tree.add("[green]SKILL.md[/green]")
            if (skill_dir / "references").exists():
                refs = skill_tree.add("[dim]references/[/dim]")
                for f in sorted((skill_dir / "references").iterdir()):
                    refs.add(f"[green]{f.name}[/green]")
            if (skill_dir / "assets").exists():
                assets = skill_tree.add("[dim]assets/[/dim]")
                for f in sorted((skill_dir / "assets").iterdir()):
                    assets.add(f"[green]{f.name}[/green]")
            if (skill_dir / "scripts").exists():
                scripts = skill_tree.add("[dim]scripts/[/dim]")
                for f in sorted((skill_dir / "scripts").iterdir()):
                    scripts.add(f"[green]{f.name}[/green]")

    if format in ("web", "all"):
        tree.add(
            f"[magenta]{slug}-site/index.html[/magenta]  <- offline interactive learning site"
        )

    if format in ("anki", "all"):
        tree.add(f"[yellow]{slug}-anki.tsv[/yellow]  <- import into Anki")

    console.print()
    console.print(tree)

    if pack.key_concepts:
        console.print("\n[bold cyan]Key Concepts:[/bold cyan]")
        for i, concept in enumerate(pack.key_concepts[:5], 1):
            console.print(f"  [dim]{i}.[/dim] {concept}")
        if len(pack.key_concepts) > 5:
            console.print(f"  [dim]... {len(pack.key_concepts) - 5} more[/dim]")

    if pack.takeaways:
        console.print("\n[bold cyan]Takeaways:[/bold cyan]")
        for t in pack.takeaways[:3]:
            console.print(f"  {t}")
        if len(pack.takeaways) > 3:
            console.print(f"  [dim]... {len(pack.takeaways) - 3} more[/dim]")

    metadata_lines: list[str] = []
    if pack.source_type.value == "repo":
        metadata_lines.append(f"[bold]Repo mode:[/bold] {pack.metadata.get('repo_mode', '-')}")
        metadata_lines.append(
            f"[bold]Files scanned:[/bold] {pack.metadata.get('total_files_scanned', '-')}"
        )
        metadata_lines.append(
            f"[bold]Files selected:[/bold] {pack.metadata.get('selected_files', '-')}"
        )
    if pack.source_type.value == "skill":
        metadata_lines.append(
            f"[bold]Imported from:[/bold] {pack.metadata.get('imported_from', pack.source_ref)}"
        )
        metadata_lines.append(
            f"[bold]Assets:[/bold] {len(pack.metadata.get('asset_files', []))}"
        )
        metadata_lines.append(
            f"[bold]References:[/bold] {len(pack.metadata.get('reference_files', []))}"
        )
    if metadata_lines:
        console.print()
        console.print(
            Panel("\n".join(metadata_lines), title="Source Metadata", border_style="blue")
        )

    console.print()

    if format == "study":
        console.print(Panel(
            f"[bold]sa quiz[/bold] {output_dir / f'{slug}.yaml'}       [dim]# interactive quiz[/dim]\n"
            f"[bold]sa review[/bold] {output_dir / f'{slug}.yaml'}     [dim]# flashcard review[/dim]\n"
            f"[bold]sa info[/bold] {output_dir / f'{slug}.yaml'}       [dim]# view full details[/dim]",
            title="Next Steps",
            border_style="dim cyan",
        ))
    elif format == "all":
        console.print(Panel(
            f"[bold]sa quiz[/bold] {output_dir / f'{slug}.yaml'}       [dim]# interactive quiz[/dim]\n"
            f"[bold]sa review[/bold] {output_dir / f'{slug}.yaml'}     [dim]# flashcard review[/dim]\n"
            f"[bold]sa info[/bold] {output_dir / f'{slug}.yaml'}       [dim]# view full details[/dim]\n"
            f"[bold]open[/bold] {output_dir / f'{slug}-site/index.html'}  [dim]# shareable offline site[/dim]\n"
            f"[bold]cp -r[/bold] {output_dir / slug} ~/.claude/skills/  [dim]# optional AI skill export[/dim]",
            title="Next Steps",
            border_style="dim cyan",
        ))
    elif format == "skill":
        console.print(Panel(
            f"[bold]Copy to your AI tool's skills directory:[/bold]\n"
            f"  cp -r {output_dir / slug} ~/.claude/skills/\n"
            f"  cp -r {output_dir / slug} ~/.cursor/skills/\n"
            f"  cp -r {output_dir / slug} .claude/skills/",
            title="Use as AI Skill",
            border_style="dim cyan",
        ))
    elif format == "web":
        console.print(Panel(
            f"Open [bold]{output_dir / f'{slug}-site/index.html'}[/bold] in any browser.\n"
            "It works offline and can be hosted directly on GitHub Pages.",
            title="Share the Learning Site",
            border_style="magenta",
        ))
    elif format == "anki":
        console.print(Panel(
            f"Import [bold]{output_dir / f'{slug}-anki.tsv'}[/bold] into Anki.\n"
            "The file already declares its separator, HTML mode, fields, and tags.",
            title="Study in Anki",
            border_style="yellow",
        ))
    console.print()


# ======================================================================
# Source conversion commands
# ======================================================================

@app.command()
def pdf(
    path: str = typer.Argument(..., help="Path to PDF file"),
    title: Optional[str] = typer.Option(None, "--title", "-t", help="Generated pack title"),
    output: str = typer.Option("./output", "--output", "-o", help="Output directory"),
    format: str = typer.Option(
        "study", "--format", "-f", help="Output: study, skill, web, anki, or all"
    ),
    lang: str = typer.Option(
        "auto", "--lang", "-l", help="Output language: auto, en, zh, ja, ... (keeps evidence verbatim)"
    ),
    concurrency: int = typer.Option(6, "--concurrency", "-c", help="Concurrent LLM calls"),
    no_cache: bool = typer.Option(False, "--no-cache", help="Disable per-section LLM cache (v0.3)"),
) -> None:
    """[bold cyan]PDF -> Study Pack[/bold cyan] Extract knowledge from a PDF and generate a full learning pack."""
    _show_banner()
    console.print(f"[bold]Parsing PDF:[/bold] [cyan]{path}[/cyan]")
    console.print("[dim]Extracting -> Notes -> Quiz -> Flashcards -> Exercises...[/dim]\n")
    try:
        engine = _make_engine(output, concurrency, no_cache, lang)
        pack = engine.from_pdf(path, title=title)
        engine.write(pack, output, format=format)
        _show_result(pack, Path(output), format=format)
    except typer.Exit:
        raise
    except Exception as e:
        _handle_error(e)


@app.command()
def video(
    source: str = typer.Argument(..., help="YouTube URL or path to video/subtitle file"),
    title: Optional[str] = typer.Option(None, "--title", "-t", help="Generated pack title"),
    output: str = typer.Option("./output", "--output", "-o", help="Output directory"),
    format: str = typer.Option(
        "study", "--format", "-f", help="Output: study, skill, web, anki, or all"
    ),
    lang: str = typer.Option(
        "auto", "--lang", "-l", help="Output language: auto, en, zh, ja, ... (keeps evidence verbatim)"
    ),
    concurrency: int = typer.Option(6, "--concurrency", "-c", help="Concurrent LLM calls"),
    no_cache: bool = typer.Option(False, "--no-cache", help="Disable per-section LLM cache (v0.3)"),
) -> None:
    """[bold cyan]Video -> Study Pack[/bold cyan] Extract knowledge from a video and generate a full learning pack."""
    _show_banner()
    console.print(f"[bold]Parsing video:[/bold] [cyan]{source}[/cyan]")
    console.print("[dim]Transcript -> Notes -> Quiz -> Flashcards -> Exercises...[/dim]\n")
    try:
        engine = _make_engine(output, concurrency, no_cache, lang)
        pack = engine.from_video(source, title=title)
        engine.write(pack, output, format=format)
        _show_result(pack, Path(output), format=format)
    except typer.Exit:
        raise
    except Exception as e:
        _handle_error(e)


@app.command()
def web(
    url: str = typer.Argument(..., help="Webpage URL"),
    title: Optional[str] = typer.Option(None, "--title", "-t", help="Generated pack title"),
    output: str = typer.Option("./output", "--output", "-o", help="Output directory"),
    format: str = typer.Option(
        "study", "--format", "-f", help="Output: study, skill, web, anki, or all"
    ),
    lang: str = typer.Option(
        "auto", "--lang", "-l", help="Output language: auto, en, zh, ja, ... (keeps evidence verbatim)"
    ),
    concurrency: int = typer.Option(6, "--concurrency", "-c", help="Concurrent LLM calls"),
    no_cache: bool = typer.Option(False, "--no-cache", help="Disable per-section LLM cache (v0.3)"),
) -> None:
    """[bold cyan]Web -> Study Pack[/bold cyan] Extract knowledge from a webpage and generate a full learning pack."""
    _show_banner()
    console.print(f"[bold]Fetching:[/bold] [cyan]{url}[/cyan]")
    console.print("[dim]Scraping -> Notes -> Quiz -> Flashcards -> Exercises...[/dim]\n")
    try:
        engine = _make_engine(output, concurrency, no_cache, lang)
        pack = engine.from_web(url, title=title)
        engine.write(pack, output, format=format)
        _show_result(pack, Path(output), format=format)
    except typer.Exit:
        raise
    except Exception as e:
        _handle_error(e)


@app.command()
def text(
    source: str = typer.Argument(..., help="Path to text/Markdown file, or inline text"),
    title: Optional[str] = typer.Option(None, "--title", "-t", help="Generated pack title"),
    output: str = typer.Option("./output", "--output", "-o", help="Output directory"),
    format: str = typer.Option(
        "study", "--format", "-f", help="Output: study, skill, web, anki, or all"
    ),
    lang: str = typer.Option(
        "auto", "--lang", "-l", help="Output language: auto, en, zh, ja, ... (keeps evidence verbatim)"
    ),
    concurrency: int = typer.Option(6, "--concurrency", "-c", help="Concurrent LLM calls"),
    no_cache: bool = typer.Option(False, "--no-cache", help="Disable per-section LLM cache (v0.3)"),
) -> None:
    """[bold cyan]Text -> Study Pack[/bold cyan] Generate a full learning pack from text or Markdown."""
    _show_banner()
    console.print(f"[bold]Parsing text:[/bold] [cyan]{source[:80]}[/cyan]")
    console.print("[dim]Extracting -> Notes -> Quiz -> Flashcards -> Exercises...[/dim]\n")
    try:
        engine = _make_engine(output, concurrency, no_cache, lang)
        pack = engine.from_text(source, title=title)
        engine.write(pack, output, format=format)
        _show_result(pack, Path(output), format=format)
    except typer.Exit:
        raise
    except Exception as e:
        _handle_error(e)


@app.command()
def audio(
    path: str = typer.Argument(..., help="Path to audio file (.mp3, .wav, .m4a, .aac, .flac, .ogg, .wma)"),
    title: Optional[str] = typer.Option(None, "--title", "-t", help="Generated pack title"),
    output: str = typer.Option("./output", "--output", "-o", help="Output directory"),
    format: str = typer.Option(
        "study", "--format", "-f", help="Output: study, skill, web, anki, or all"
    ),
    lang: str = typer.Option(
        "auto", "--lang", "-l", help="Output language: auto, en, zh, ja, ... (keeps evidence verbatim)"
    ),
    concurrency: int = typer.Option(6, "--concurrency", "-c", help="Concurrent LLM calls"),
    no_cache: bool = typer.Option(False, "--no-cache", help="Disable per-section LLM cache (v0.3)"),
) -> None:
    """[bold cyan]Audio -> Study Pack[/bold cyan] Transcribe audio and generate a full learning pack."""
    _show_banner()
    console.print(f"[bold]Transcribing audio:[/bold] [cyan]{path}[/cyan]")
    console.print("[dim]Transcribing -> Notes -> Quiz -> Flashcards -> Exercises...[/dim]\n")
    try:
        engine = _make_engine(output, concurrency, no_cache, lang)
        pack = engine.from_audio(path, title=title)
        engine.write(pack, output, format=format)
        _show_result(pack, Path(output), format=format)
    except typer.Exit:
        raise
    except Exception as e:
        _handle_error(e)


@app.command()
def auto(
    source: str = typer.Argument(
        ...,
        help="Any source: PDF, YouTube URL, webpage, audio file, repo path, GitHub repo, skill dir, or text file",
    ),
    title: Optional[str] = typer.Option(None, "--title", "-t", help="Generated pack title"),
    output: str = typer.Option("./output", "--output", "-o", help="Output directory"),
    format: str = typer.Option(
        "study", "--format", "-f", help="Output: study, skill, web, anki, or all"
    ),
    lang: str = typer.Option(
        "auto", "--lang", "-l", help="Output language: auto, en, zh, ja, ... (keeps evidence verbatim)"
    ),
    concurrency: int = typer.Option(6, "--concurrency", "-c", help="Concurrent LLM calls"),
    no_cache: bool = typer.Option(False, "--no-cache", help="Disable per-section LLM cache (v0.3)"),
) -> None:
    """[bold green]Auto -> Pack[/bold green] Auto-detect source type and generate a full learning pack."""
    _show_banner()
    console.print(f"[bold]Auto-detecting:[/bold] [cyan]{source[:80]}[/cyan]")
    console.print("[dim]Detecting -> Extracting -> Generating study pack...[/dim]\n")
    try:
        engine = _make_engine(output, concurrency, no_cache, lang)
        pack = engine.from_source(source, title=title)
        engine.write(pack, output, format=format)
        _show_result(pack, Path(output), format=format)
    except typer.Exit:
        raise
    except Exception as e:
        _handle_error(e)


@app.command()
def repo(
    source: str = typer.Argument(..., help="Path to a local repository or a public GitHub repo URL"),
    title: Optional[str] = typer.Option(None, "--title", "-t", help="Generated pack title"),
    output: str = typer.Option("./output", "--output", "-o", help="Output directory"),
    format: str = typer.Option(
        "study", "--format", "-f", help="Output: study, skill, web, anki, or all"
    ),
    lang: str = typer.Option(
        "auto", "--lang", "-l", help="Output language: auto, en, zh, ja, ... (keeps evidence verbatim)"
    ),
    concurrency: int = typer.Option(6, "--concurrency", "-c", help="Concurrent LLM calls"),
    no_cache: bool = typer.Option(False, "--no-cache", help="Disable per-section LLM cache (v0.3)"),
) -> None:
    """[bold cyan]Repo -> Study Pack[/bold cyan] Extract onboarding knowledge from a code repository."""
    _show_banner()
    console.print(f"[bold]Scanning repository:[/bold] [cyan]{source}[/cyan]")
    console.print("[dim]Docs-first scan -> Notes -> Quiz -> Flashcards -> Exercises...[/dim]\n")
    try:
        engine = _make_engine(output, concurrency, no_cache, lang)
        pack = engine.from_repo(source, title=title)
        engine.write(pack, output, format=format)
        _show_result(pack, Path(output), format=format)
    except typer.Exit:
        raise
    except Exception as e:
        _handle_error(e)


@app.command("import-skill")
def import_skill(
    source: str = typer.Argument(..., help="Path to a skill directory or SKILL.md file"),
    title: Optional[str] = typer.Option(None, "--title", "-t", help="Generated pack title"),
    output: str = typer.Option("./output", "--output", "-o", help="Output directory"),
    format: str = typer.Option(
        "study", "--format", "-f", help="Output: study, skill, web, anki, or all"
    ),
) -> None:
    """[bold cyan]Import Skill[/bold cyan] Convert an existing SKILL.md package back into a study pack."""
    _show_banner()
    console.print(f"[bold]Importing skill:[/bold] [cyan]{source}[/cyan]\n")
    try:
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
            progress.add_task("Importing -> Rebuilding study pack -> Exporting...", total=None)
            engine = Engine()
            pack = engine.from_skill(source, title=title)
            engine.write(pack, output, format=format)
        _show_result(pack, Path(output), format=format)
    except typer.Exit:
        raise
    except Exception as e:
        _handle_error(e)


@app.command()
def lint(
    source: str = typer.Argument(..., help="Path to a skill directory or SKILL.md file"),
) -> None:
    """[bold yellow]Lint[/bold yellow] Validate a SKILL.md package for packaging and data issues."""
    _show_banner()
    console.print(f"[bold]Linting skill:[/bold] [cyan]{source}[/cyan]\n")

    result = SkillLinter().lint(source)

    if result.errors:
        error_table = Table(title="Errors", border_style="red")
        error_table.add_column("Path", style="bold red")
        error_table.add_column("Message")
        for issue in result.errors:
            error_table.add_row(issue.path or "-", issue.message)
        console.print(error_table)

    if result.warnings:
        warning_table = Table(title="Warnings", border_style="yellow")
        warning_table.add_column("Path", style="bold yellow")
        warning_table.add_column("Message")
        for issue in result.warnings:
            warning_table.add_row(issue.path or "-", issue.message)
        console.print(warning_table)

    if result.ok:
        console.print(Panel("[bold green]No blocking errors found.[/bold green]", title="Lint Result", border_style="green"))
        return

    raise typer.Exit(1)


@app.command()
def package(
    source: str = typer.Argument(..., help="Path to a skill directory or SKILL.md file"),
    output: Optional[str] = typer.Option(
        None,
        "--output",
        "-o",
        help="Destination .zip file path (defaults to <skill-dir>.zip)",
    ),
    skip_lint: bool = typer.Option(
        False, "--skip-lint", help="Package without running SkillLinter first"
    ),
) -> None:
    """[bold yellow]Package[/bold yellow] Lint and zip a SKILL.md directory for Agensi or other agent marketplaces."""
    _show_banner()
    console.print(f"[bold]Packaging skill:[/bold] [cyan]{source}[/cyan]\n")
    try:
        if not skip_lint:
            result = SkillLinter().lint(source)
            if result.errors:
                error_table = Table(title="Blocking Lint Errors", border_style="red")
                error_table.add_column("Path", style="bold red")
                error_table.add_column("Message")
                for issue in result.errors:
                    error_table.add_row(issue.path or "-", issue.message)
                console.print(error_table)
                raise typer.Exit(1)
            if result.warnings:
                warning_table = Table(title="Warnings", border_style="yellow")
                warning_table.add_column("Path", style="bold yellow")
                warning_table.add_column("Message")
                for issue in result.warnings:
                    warning_table.add_row(issue.path or "-", issue.message)
                console.print(warning_table)

        zip_path = SkillExporter.package_zip(source, output_zip=output)
        console.print(
            Panel(
                f"[bold green]Skill archive ready![/bold green]\n\n"
                f"[bold]Archive:[/bold] [cyan]{zip_path}[/cyan]\n"
                f"[dim]Upload directly to Agensi (https://www.agensi.io/sell) or unzip into ~/.claude/skills/[/dim]",
                title="Package",
                border_style="green",
            )
        )
    except typer.Exit:
        raise
    except Exception as e:
        _handle_error(e)


# ======================================================================
# Interactive modes
# ======================================================================

@app.command()
def quiz(
    path: str = typer.Argument(..., help="Path to generated pack YAML file"),
    count: Optional[int] = typer.Option(None, "--count", "-n", help="Number of questions"),
    difficulty: Optional[str] = typer.Option(None, "--difficulty", "-d", help="Filter: easy/medium/hard"),
    no_shuffle: bool = typer.Option(False, "--no-shuffle", help="Keep original question order"),
) -> None:
    """[bold green]Quiz[/bold green] Interactive knowledge quiz (6 question types)."""
    try:
        from skill_anything.interactive.quiz_runner import QuizRunner
        pack = Engine.load(path)
        QuizRunner(pack).run(count=count, shuffle=not no_shuffle, difficulty=difficulty)
    except typer.Exit:
        raise
    except Exception as e:
        _handle_error(e)


@app.command()
def review(
    path: str = typer.Argument(..., help="Path to generated pack YAML file"),
    count: Optional[int] = typer.Option(None, "--count", "-n", help="Number of flashcards"),
    no_shuffle: bool = typer.Option(False, "--no-shuffle", help="Keep original card order"),
) -> None:
    """[bold magenta]Review[/bold magenta] Flashcard review with multi-round repetition."""
    try:
        from skill_anything.interactive.review_runner import ReviewRunner
        pack = Engine.load(path)
        ReviewRunner(pack).run(count=count, shuffle=not no_shuffle)
    except typer.Exit:
        raise
    except Exception as e:
        _handle_error(e)


# ======================================================================
# Export
# ======================================================================

@app.command()
def export(
    path: str = typer.Argument(..., help="Path to generated pack YAML file"),
    format: str = typer.Option(
        "skill", "--format", "-f", help="Export: study, skill, web, anki, or all"
    ),
    output: str = typer.Option("./output", "--output", "-o", help="Output directory"),
) -> None:
    """[bold yellow]Export[/bold yellow] Convert an existing YAML pack to a different format.

    Export as SKILL.md directory (Claude Code / Cursor / Codex compatible):
      sa export output/my-skill.yaml --format skill

    Export as study guide (Markdown):
      sa export output/my-skill.yaml --format study

    Export as a shareable offline site or Anki deck:
      sa export output/my-skill.yaml --format web
      sa export output/my-skill.yaml --format anki

    Export every format:
      sa export output/my-skill.yaml --format all
    """
    _show_banner()
    console.print(f"[bold]Loading:[/bold] [cyan]{path}[/cyan]")
    console.print(f"[bold]Format:[/bold] [cyan]{format}[/cyan]\n")
    try:
        pack = Engine.load(path)
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            progress.add_task(f"Exporting as {format}...", total=None)
            engine = Engine()
            engine.write(pack, output, format=format)
        _show_result(pack, Path(output), format=format)
    except typer.Exit:
        raise
    except Exception as e:
        _handle_error(e)


@app.command()
def share(
    path: str = typer.Argument(..., help="Path to generated pack YAML file"),
    output: str = typer.Option("./output", "--output", "-o", help="Output directory"),
    no_zip: bool = typer.Option(False, "--no-zip", help="Skip the ready-to-send ZIP archive"),
) -> None:
    """[bold magenta]Share[/bold magenta] Build an offline learning site and ZIP it."""
    from shutil import make_archive

    _show_banner()
    try:
        pack = Engine.load(path)
        index = Engine().write_web(pack, output)
        archive: Path | None = None
        if not no_zip:
            site_dir = index.parent
            archive = Path(
                make_archive(
                    str(site_dir),
                    "zip",
                    root_dir=str(site_dir.parent),
                    base_dir=site_dir.name,
                )
            )

        message = (
            f"[bold green]Share bundle ready![/bold green]\n\n"
            f"Site: [cyan]{index}[/cyan]"
        )
        if archive:
            message += f"\nZIP:  [magenta]{archive}[/magenta]"
        message += "\n\nThe site is self-contained and works without Python or internet access."
        console.print(Panel(message, title="📣 Share & Learn", border_style="magenta"))
    except typer.Exit:
        raise
    except Exception as e:
        _handle_error(e)


# ======================================================================
# Utility
# ======================================================================

@app.command()
def audit(
    path: str = typer.Argument(..., help="Path to generated pack YAML file"),
    strict: bool = typer.Option(
        False, "--strict", help="Fail when any interactive item lacks source evidence",
    ),
    json_output: bool = typer.Option(
        False, "--json", "-j", help="Output as JSON"
    ),
) -> None:
    """[bold yellow]Audit[/bold yellow] Check a pack's structure and source-evidence coverage."""
    try:
        pack = Engine.load(path)
        report = audit_pack(pack, strict=strict)
    except typer.Exit:
        raise
    except Exception as e:
        _handle_error(e)

    if json_output:
        typer.echo(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
    else:
        _show_banner()
        coverage = report.metrics["citation_coverage"] * 100
        console.print(
            Panel(
                f"[bold]{pack.title}[/bold]\n\n"
                f"Citation coverage: [cyan]{coverage:.1f}%[/cyan]\n"
                f"Knowledge evidence quotes: [cyan]{report.metrics['knowledge_evidence']}[/cyan]\n"
                f"Errors: [red]{len(report.errors)}[/red]  "
                f"Warnings: [yellow]{len(report.warnings)}[/yellow]",
                title="Pack Audit",
                border_style="green" if report.ok else "red",
            )
        )
        for issue in report.issues:
            color = "red" if issue.severity == "error" else "yellow"
            console.print(f"[{color}]{issue.severity.upper()}[/{color}] {issue.code}: {issue.message}")
        if report.ok:
            console.print("\n[bold green]Audit passed.[/bold green]")

    if not report.ok:
        raise typer.Exit(1)


@app.command()
def info(
    path: str = typer.Argument(..., help="Path to generated pack YAML file"),
    json_output: bool = typer.Option(False, "--json", "-j", help="Output as JSON"),
) -> None:
    """[bold yellow]Info[/bold yellow] View generated pack details."""
    try:
        pack = Engine.load(path)
    except Exception as e:
        _handle_error(e)
    if json_output:
        rprint(json.dumps(pack.to_dict(), indent=2, ensure_ascii=False))
        return

    _show_banner()
    console.print(Panel(
        f"[bold]{pack.title}[/bold]\n\n"
        f"[bold]Source type:[/bold] {pack.source_type.value}\n"
        f"[bold]Source:[/bold] {pack.source_ref}",
        title="Pack Info", border_style="cyan",
    ))

    stats = pack.stats
    table = Table(border_style="cyan")
    table.add_column("Item", style="bold")
    table.add_column("Count", justify="right")
    for key, label in [("key_concepts", "Key Concepts"), ("glossary", "Glossary"),
                       ("timeline", "Outline"), ("quiz_questions", "Quiz Questions"),
                       ("flashcards", "Flashcards"), ("exercises", "Exercises"),
                       ("takeaways", "Takeaways"), ("citations", "Source Evidence")]:
        val = stats.get(key, 0)
        if val:
            table.add_row(label, str(val))
    console.print(table)

    console.print(f"\n[bold]Summary:[/bold]\n  {pack.summary}")

    if pack.key_concepts:
        console.print("\n[bold]Key Concepts:[/bold]")
        for i, c in enumerate(pack.key_concepts, 1):
            console.print(f"  {i}. {c}")

    if pack.glossary:
        console.print("\n[bold]Glossary:[/bold]")
        g_table = Table(border_style="dim")
        g_table.add_column("Term", style="bold", max_width=20)
        g_table.add_column("Definition", max_width=60)
        for g in pack.glossary[:10]:
            g_table.add_row(g.term, g.definition[:60])
        console.print(g_table)

    if pack.takeaways:
        console.print("\n[bold]Takeaways:[/bold]")
        for t in pack.takeaways:
            console.print(f"  {t}")

    if pack.learning_path:
        console.print("\n[bold]Learning Path:[/bold]")
        for section, items in pack.learning_path.items():
            label = {"prerequisites": "Prerequisites", "next_steps": "Next Steps", "resources": "Resources"}.get(section, section)
            console.print(f"  [bold]{label}:[/bold]")
            for item in items:
                console.print(f"    - {item}")

    interesting_metadata = {
        key: value
        for key, value in pack.metadata.items()
        if key in {"repo_mode", "repo_label", "total_files_scanned", "selected_files", "imported_from", "skill_name"}
    }
    if interesting_metadata:
        console.print("\n[bold]Metadata:[/bold]")
        for key, value in interesting_metadata.items():
            console.print(f"  [bold]{key}:[/bold] {value}")

    console.print()


@app.command()
def doctor(
    ping_api: bool = typer.Option(
        False, "--ping", help="Send a minimal live chat request to verify connectivity",
    ),
    json_output: bool = typer.Option(False, "--json", "-j", help="Output diagnostics as JSON"),
) -> None:
    """[bold cyan]Doctor[/bold cyan] Inspect LLM provider config (DeepSeek/OpenAI/Qwen/Ollama) and parsers."""
    import importlib.util
    import os

    from skill_anything import llm as llm_module

    cfg = llm_module.resolve_config()
    parsers = {
        "pdf": any(importlib.util.find_spec(m) is not None for m in ("pdfplumber", "fitz", "pypdf")),
        "web": importlib.util.find_spec("bs4") is not None,
        "video": importlib.util.find_spec("youtube_transcript_api") is not None,
        "audio_local_whisper": importlib.util.find_spec("whisper") is not None,
    }
    fast_reasoning = llm_module.is_reasoning_model(cfg["fast_model"])
    smart_reasoning = llm_module.is_reasoning_model(cfg["smart_model"])

    ping_ok: bool | None = None
    ping_detail = ""
    if ping_api:
        ping_ok, ping_detail = llm_module.ping(model=cfg["fast_model"])

    report = {
        "version": __version__,
        "available": cfg["available"],
        "provider": cfg["provider"],
        "key_source": cfg["key_source"] or None,
        "api_base": cfg["api_base"] or "https://api.openai.com/v1",
        "fast_model": cfg["fast_model"],
        "fast_is_reasoning": fast_reasoning,
        "smart_model": cfg["smart_model"],
        "smart_is_reasoning": smart_reasoning,
        "json_mode_fast": not fast_reasoning,
        "image_available": cfg["image_available"],
        "concept_map_mode": "image-api" if cfg["image_available"] else "mermaid-auto",
        "proxy": cfg["proxy"] or None,
        "disable_thinking": cfg["disable_thinking"],
        "max_retries": cfg["max_retries"],
        "language": os.getenv("SKILL_ANYTHING_LANG", "auto"),
        "parsers": parsers,
    }
    if ping_api:
        report["ping"] = {"ok": ping_ok, "detail": ping_detail}

    if json_output:
        typer.echo(json.dumps(report, indent=2, ensure_ascii=False))
        if ping_api and not ping_ok:
            raise typer.Exit(1)
        return

    _show_banner()
    table = Table(title="Skill-Anything Doctor", border_style="cyan")
    table.add_column("Check", style="bold")
    table.add_column("Value")
    table.add_row(
        "LLM Backend",
        f"[green]{cfg['provider']}[/green] ({cfg['key_source']})"
        if cfg["available"]
        else "[yellow]offline (no API key found)[/yellow]",
    )
    table.add_row("API Base", report["api_base"])
    table.add_row(
        "Fast Model (map)",
        f"{cfg['fast_model']} ({'reasoning' if fast_reasoning else 'json_object mode'})",
    )
    table.add_row(
        "Smart Model (reduce)",
        f"{cfg['smart_model']} ({'reasoning' if smart_reasoning else 'json_object mode'})",
    )
    table.add_row(
        "Concept Map",
        f"[green]Image API ({cfg['image_model']})[/green]"
        if cfg["image_available"]
        else "[cyan]Mermaid diagram (text-only API auto-fallback)[/cyan]",
    )
    table.add_row("Output Language", str(report["language"]))
    if cfg["disable_thinking"]:
        table.add_row("Thinking Mode", "disabled (chat_template_kwargs.enable_thinking=false)")
    if cfg["proxy"]:
        table.add_row("Proxy", str(cfg["proxy"]))
    parser_summary = ", ".join(
        f"{name}: {'ok' if ok else 'missing'}" for name, ok in parsers.items()
    )
    table.add_row("Optional Parsers", parser_summary)
    if ping_api:
        status_str = f"[green]OK[/green] ({ping_detail})" if ping_ok else f"[red]FAILED[/red] ({ping_detail})"
        table.add_row("Live Ping", status_str)
    console.print(table)

    if not cfg["available"]:
        console.print(
            "\n[dim]Tip: set DEEPSEEK_API_KEY, OPENAI_API_KEY, DASHSCOPE_API_KEY, or "
            "SKILL_ANYTHING_API_KEY in .env to enable LLM generation.[/dim]"
        )
    if ping_api and not ping_ok:
        raise typer.Exit(1)


@app.command()
def version() -> None:
    """Show version."""
    rprint(f"[bold cyan]Skill-Anything[/bold cyan] v{__version__}")


if __name__ == "__main__":
    app()
