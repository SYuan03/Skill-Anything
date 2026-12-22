#!/usr/bin/env python3
"""Render a Skill-Anything structured pack (.json/.yaml) into shareable deliverables.

Generates any combination of:
- study: <slug>.md (12-section Markdown study guide with inline citations)
- web:   <slug>-site/index.html (single-file interactive offline learning site)
- anki:  <slug>-anki.tsv (import-ready Anki deck with HTML fields & citations)
- skill: <slug>/ (standalone child SKILL.md directory)

Pure local file generation — zero network access, zero environment variable reads.

Usage:
    python scripts/render_outputs.py output/pack.json --output output --format all
    python scripts/render_outputs.py output/pack.yaml --output output --format web
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60].strip("-") or "study-pack"


def load_pack(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Pack file not found: {path}")
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        data = json.loads(text)
    else:
        import yaml  # type: ignore[import-not-found]

        data = yaml.safe_load(text)
    if not isinstance(data, dict):
        raise ValueError(f"Expected a top-level mapping in {path}")
    return data


def _esc_cell(val: str) -> str:
    return str(val).replace("|", r"\|").replace("\n", " ").strip()


def _citation_label(cite: Any) -> str:
    if not isinstance(cite, dict):
        return ""
    section = str(cite.get("section", "")).strip()
    locator = str(cite.get("locator", "")).strip()
    if section and locator and locator.lower() not in section.lower():
        return f"{section} ({locator})"
    return section or locator


def render_markdown(pack: dict[str, Any], *, concept_map: str | None = None) -> str:
    title = str(pack.get("title") or "Study Pack")
    source_type = str(pack.get("source_type") or "source").upper()
    source_ref = str(pack.get("source_ref") or "")
    summary = str(pack.get("summary") or "")
    detailed_notes = str(pack.get("detailed_notes") or "")
    key_concepts = pack.get("key_concepts") or []
    glossary = pack.get("glossary") or []
    timeline = pack.get("timeline") or []
    cheat_sheet = str(pack.get("cheat_sheet") or "")
    takeaways = pack.get("takeaways") or []
    quiz_questions = pack.get("quiz_questions") or []
    flashcards = pack.get("flashcards") or []
    exercises = pack.get("practice_exercises") or []
    learning_path = pack.get("learning_path") or {}

    lines = [f"# {title}", "", f"> {source_type}: `{source_ref}`", "", "---", "", "## Table of Contents", ""]
    toc = ["[Overview](#overview)"]
    if concept_map:
        toc.append("[Concept Map](#concept-map)")
    if timeline:
        toc.append("[Outline](#outline)")
    if detailed_notes:
        toc.append("[Detailed Notes](#detailed-notes)")
    if key_concepts:
        toc.append("[Key Concepts](#key-concepts)")
    if glossary:
        toc.append("[Glossary](#glossary)")
    if cheat_sheet:
        toc.append("[Cheat Sheet](#cheat-sheet)")
    if takeaways:
        toc.append("[Takeaways](#takeaways)")
    if quiz_questions:
        toc.append(f"[Quiz ({len(quiz_questions)}q)](#quiz)")
    if flashcards:
        toc.append(f"[Flashcards ({len(flashcards)})](#flashcards)")
    if exercises:
        toc.append(f"[Exercises ({len(exercises)})](#exercises)")
    if learning_path:
        toc.append("[Learning Path](#learning-path)")
    for idx, item in enumerate(toc, 1):
        lines.append(f"{idx}. {item}")
    lines.extend(["", "---", "", "## Overview", "", summary, "", "---", ""])

    if concept_map:
        lines.extend(["## Concept Map", "", f"![Concept Map]({concept_map})", "", "---", ""])

    if timeline:
        lines.extend(["## Outline", "", "| Position | Topic | Summary |", "|:---------|:------|:--------|"])
        for t in timeline:
            if isinstance(t, dict):
                lines.append(
                    f"| `{_esc_cell(t.get('position', ''))}` | **{_esc_cell(t.get('title', ''))}** | "
                    f"{_esc_cell(t.get('summary', ''))} |"
                )
        lines.extend(["", "---", ""])

    if detailed_notes:
        lines.extend(["## Detailed Notes", "", detailed_notes, "", "---", ""])

    if key_concepts:
        lines.extend(["## Key Concepts", ""])
        for idx, c in enumerate(key_concepts, 1):
            lines.extend([f"**{idx}.** {c}", ""])
        lines.extend(["---", ""])

    if glossary:
        lines.extend(["## Glossary", "", "| Term | Definition | Related |", "|:-----|:-----------|:--------|"])
        for g in glossary:
            if isinstance(g, dict):
                rel = ", ".join(str(x) for x in (g.get("related_terms") or [])) or "-"
                lines.append(
                    f"| **{_esc_cell(g.get('term', ''))}** | {_esc_cell(g.get('definition', ''))} | "
                    f"{_esc_cell(rel)} |"
                )
        lines.extend(["", "---", ""])

    if cheat_sheet:
        lines.extend(["## Cheat Sheet", "", cheat_sheet, "", "---", ""])

    if takeaways:
        lines.extend(["## Takeaways", ""])
        for item in takeaways:
            lines.append(f"- {item}")
        lines.extend(["", "---", ""])

    if quiz_questions:
        lines.extend(["## Quiz", ""])
        for idx, q in enumerate(quiz_questions, 1):
            if not isinstance(q, dict):
                continue
            qtype = str(q.get("type", "multiple_choice"))
            diff = str(q.get("difficulty", "medium")).upper()[:1]
            lines.extend([f"### Q{idx} [{qtype}] ({diff})", "", f"**{q.get('question', '')}**", ""])
            for opt in q.get("options") or []:
                lines.append(f"- {opt}")
            if q.get("options"):
                lines.append("")
            lines.extend(["<details><summary>Answer</summary>", "", f"**{q.get('answer', '')}**", ""])
            if q.get("explanation"):
                lines.extend([f"_{q['explanation']}_", ""])
            src = q.get("source")
            if isinstance(src, dict) and src.get("excerpt"):
                lines.extend([f'> Source ({_citation_label(src)}): “{src["excerpt"]}”', ""])
            lines.extend(["</details>", ""])
        lines.extend(["---", ""])

    if flashcards:
        lines.extend(["## Flashcards", ""])
        for idx, card in enumerate(flashcards, 1):
            if not isinstance(card, dict):
                continue
            tags = " ".join(f"`{t}`" for t in (card.get("tags") or []))
            lines.extend([f"**{idx}. {card.get('front', '')}** {tags}".rstrip(), f"> {card.get('back', '')}"])
            src = card.get("source")
            if isinstance(src, dict) and src.get("excerpt"):
                lines.append(f'> Source ({_citation_label(src)}): “{src["excerpt"]}”')
            lines.append("")
        lines.extend(["---", ""])

    if exercises:
        lines.extend(["## Exercises", ""])
        for idx, ex in enumerate(exercises, 1):
            if not isinstance(ex, dict):
                continue
            diff = str(ex.get("difficulty", "medium")).upper()[:1]
            lines.extend([f"### Exercise {idx}: {ex.get('title', '')} ({diff})", "", str(ex.get("description", "")), ""])
            if ex.get("hints"):
                lines.append("**Hints:**")
                for h in ex["hints"]:
                    lines.append(f"- {h}")
                lines.append("")
            if ex.get("solution"):
                lines.extend(["<details><summary>Solution</summary>", "", str(ex["solution"]), "", "</details>", ""])
            src = ex.get("source")
            if isinstance(src, dict) and src.get("excerpt"):
                lines.extend([f'> Source ({_citation_label(src)}): “{src["excerpt"]}”', ""])
        lines.extend(["---", ""])

    if isinstance(learning_path, dict) and any(learning_path.values()):
        lines.extend(["## Learning Path", ""])
        for key, heading in [
            ("prerequisites", "Prerequisites"),
            ("next_steps", "Next Steps"),
            ("resources", "Recommended Resources"),
        ]:
            items = learning_path.get(key) or []
            if items:
                lines.append(f"### {heading}")
                for item in items:
                    lines.append(f"- {item}")
                lines.append("")
        lines.extend(["---", ""])

    lines.append("*Generated by [Skill-Anything](https://github.com/SYuan03/Skill-Anything)*")
    return "\n".join(lines)


def write_anki_tsv(pack: dict[str, Any], out_dir: Path) -> Path:
    def _h(val: Any) -> str:
        return html.escape(str(val or ""), quote=False).replace("\n", "<br>")

    def _tag(val: str) -> str:
        return "-".join(val.strip().lower().split()).replace("_", "-")

    def _with_cite(text: str, cite: Any) -> str:
        if not isinstance(cite, dict) or not cite.get("excerpt"):
            return text
        return f'{text}<br><br><small>Source ({_h(_citation_label(cite))}): “{_h(cite["excerpt"])}”</small>'

    title = str(pack.get("title") or "Study Pack")
    slug = slugify(title)
    path = out_dir / f"{slug}-anki.tsv"
    topic_tag = _tag(slug)

    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write("#separator:Tab\n#html:true\n#columns:Front\tBack\tTags\n#tags column:3\n")
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        for card in pack.get("flashcards") or []:
            if not isinstance(card, dict):
                continue
            tags = ["skill-anything", topic_tag, "flashcard"] + [
                _tag(str(t)) for t in (card.get("tags") or [])
            ]
            writer.writerow(
                [
                    _h(card.get("front")),
                    _with_cite(_h(card.get("back")), card.get("source")),
                    " ".join(dict.fromkeys(filter(None, tags))),
                ]
            )
        for q in pack.get("quiz_questions") or []:
            if not isinstance(q, dict):
                continue
            front = _h(q.get("question"))
            opts = q.get("options") or []
            if opts:
                front += "<br><br>" + "<br>".join(_h(o) for o in opts)
            back = f"<strong>Answer:</strong> {_h(q.get('answer'))}"
            if q.get("explanation"):
                back += f"<br><br>{_h(q.get('explanation'))}"
            back = _with_cite(back, q.get("source"))
            tags = [
                "skill-anything",
                topic_tag,
                "quiz",
                _tag(str(q.get("difficulty", "medium"))),
                _tag(str(q.get("type", "multiple_choice"))),
            ]
            writer.writerow([front, back, " ".join(filter(None, tags))])
    return path


def write_interactive_site(pack: dict[str, Any], out_dir: Path) -> Path:
    title = str(pack.get("title") or "Study Pack")
    site_dir = out_dir / f"{slugify(title)}-site"
    site_dir.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(pack, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    template_path = Path(__file__).resolve().parent.parent / "assets" / "site-template.html"
    template = template_path.read_text(encoding="utf-8")
    page = (
        template.replace("__PACK_JSON__", payload)
        .replace("__PACK_TITLE__", html.escape(title, quote=True))
        .replace("__GENERATED_DATE__", generated)
    )
    index = site_dir / "index.html"
    index.write_text(page, encoding="utf-8")
    return index


def write_child_skill(
    pack: dict[str, Any], out_dir: Path, *, concept_map_src: Path | None = None
) -> Path:
    title = str(pack.get("title") or "Study Pack")
    slug = slugify(title)
    skill_dir = out_dir / slug
    refs_dir = skill_dir / "references"
    assets_dir = skill_dir / "assets"
    skill_dir.mkdir(parents=True, exist_ok=True)
    refs_dir.mkdir(exist_ok=True)
    assets_dir.mkdir(exist_ok=True)

    has_map = False
    if concept_map_src and concept_map_src.exists():
        shutil.copy2(concept_map_src, assets_dir / "concept-map.png")
        has_map = True

    concepts = pack.get("key_concepts") or []
    triggers = []
    for c in concepts[:5]:
        name = " ".join(str(c).split(":")[0].strip().strip("*").split())
        if name:
            triggers.append(f'"{name.lower()}"')
    trigger_str = ", ".join(triggers) if triggers else f'"{title.lower()}"'
    desc = (
        f"Use when the user asks about {trigger_str}, or studies {title.lower()}. "
        f"Provides grounded study notes, glossary, quizzes, flashcards, and practice exercises."
    )
    if len(desc) > 1024:
        desc = desc[:1021].rstrip() + "..."

    md_lines = [
        "---",
        f"name: {slug}",
        "description: >-",
        f"  {desc}",
        'version: "1.0.0"',
        "---",
        "",
        f"# {title}",
        "",
    ]
    if pack.get("summary"):
        md_lines.extend(["## Overview", "", str(pack["summary"]), ""])
    if concepts:
        md_lines.extend(["## Key Concepts", ""])
        for i, c in enumerate(concepts, 1):
            md_lines.append(f"{i}. {c}")
        md_lines.append("")
    if pack.get("cheat_sheet"):
        md_lines.extend(["## Cheat Sheet", "", str(pack["cheat_sheet"]), ""])
    if pack.get("takeaways"):
        md_lines.extend(["## Takeaways", ""])
        for t in pack["takeaways"]:
            md_lines.append(f"- {t}")
        md_lines.append("")

    ref_lines: list[str] = []
    if pack.get("detailed_notes"):
        (refs_dir / "detailed-notes.md").write_text(
            f"# {title} — Detailed Notes\n\n{pack['detailed_notes']}\n", encoding="utf-8"
        )
        ref_lines.append("- **`references/detailed-notes.md`** — Comprehensive structured notes")
    if pack.get("glossary"):
        gl = [f"# {title} — Glossary", "", "| Term | Definition | Related |", "|:-----|:-----------|:--------|"]
        for g in pack["glossary"]:
            if isinstance(g, dict):
                rel = ", ".join(str(x) for x in (g.get("related_terms") or [])) or "—"
                gl.append(f"| **{_esc_cell(g.get('term', ''))}** | {_esc_cell(g.get('definition', ''))} | {_esc_cell(rel)} |")
        (refs_dir / "glossary.md").write_text("\n".join(gl) + "\n", encoding="utf-8")
        ref_lines.append("- **`references/glossary.md`** — Domain terms and definitions")
    if isinstance(pack.get("learning_path"), dict) and any(pack["learning_path"].values()):
        lp = [f"# {title} — Learning Path", ""]
        for key, heading in [("prerequisites", "Prerequisites"), ("next_steps", "Next Steps"), ("resources", "Recommended Resources")]:
            items = pack["learning_path"].get(key) or []
            if items:
                lp.extend([f"## {heading}", ""])
                lp.extend(f"- {it}" for it in items)
                lp.append("")
        (refs_dir / "learning-path.md").write_text("\n".join(lp), encoding="utf-8")
        ref_lines.append("- **`references/learning-path.md`** — Prerequisites, next steps, and resources")

    asset_lines: list[str] = []
    for key, fname, label in [
        ("quiz_questions", "quiz.json", "quiz questions"),
        ("flashcards", "flashcards.json", "spaced-repetition flashcards"),
        ("practice_exercises", "exercises.json", "hands-on practice exercises"),
    ]:
        items = pack.get(key) or []
        if items:
            (assets_dir / fname).write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
            asset_lines.append(f"- **`assets/{fname}`** — {len(items)} {label}")
    if has_map:
        asset_lines.append("- **`assets/concept-map.png`** — Visual concept map diagram")

    if ref_lines or asset_lines:
        md_lines.extend(["## Additional Resources", ""])
        if ref_lines:
            md_lines.extend(["### Reference Files", "", *ref_lines, ""])
        if asset_lines:
            md_lines.extend(["### Data Assets", "", *asset_lines, ""])

    md_lines.append("*Exported with [Skill-Anything](https://github.com/SYuan03/Skill-Anything)*")
    (skill_dir / "SKILL.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    for d in (refs_dir, assets_dir):
        if d.exists() and not any(d.iterdir()):
            d.rmdir()
    return skill_dir


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Render a Skill-Anything pack (.json/.yaml) into Markdown, interactive HTML site, Anki TSV, and child SKILL.md."
    )
    parser.add_argument("pack", type=Path, help="Path to structured pack (.json or .yaml)")
    parser.add_argument("-o", "--output", type=Path, default=Path("./output"), help="Output directory")
    parser.add_argument(
        "-f",
        "--format",
        choices=["study", "web", "anki", "skill", "all"],
        default="all",
        help="Format(s) to render (default: all)",
    )
    parser.add_argument("--concept-map", type=Path, help="Optional concept map PNG path to include")
    args = parser.parse_args()

    try:
        pack = load_pack(args.pack)
        args.output.mkdir(parents=True, exist_ok=True)
        slug = slugify(str(pack.get("title") or args.pack.stem))
        written: list[str] = []

        cmap_name: str | None = None
        if args.concept_map and args.concept_map.exists():
            dest_map = args.output / f"{slug}-concept-map.png"
            if args.concept_map.resolve() != dest_map.resolve():
                shutil.copy2(args.concept_map, dest_map)
            cmap_name = dest_map.name

        if args.format in {"study", "all"}:
            md_path = args.output / f"{slug}.md"
            md_path.write_text(render_markdown(pack, concept_map=cmap_name), encoding="utf-8")
            written.append(str(md_path))
        if args.format in {"web", "all"}:
            site_index = write_interactive_site(pack, args.output)
            written.append(str(site_index))
        if args.format in {"anki", "all"}:
            anki_path = write_anki_tsv(pack, args.output)
            written.append(str(anki_path))
        if args.format in {"skill", "all"}:
            skill_dir = write_child_skill(pack, args.output, concept_map_src=args.concept_map)
            written.append(str(skill_dir))

        print(json.dumps({"ok": True, "written": written}, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
