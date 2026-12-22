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
    page = (
        _SITE_TEMPLATE.replace("__PACK_JSON__", payload)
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


_SITE_TEMPLATE = r'''<!doctype html>
<html lang="en" data-theme="light">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="description" content="Interactive study pack for __PACK_TITLE__">
  <title>__PACK_TITLE__ · Skill-Anything</title>
  <style>
    :root{--bg:#f6f7fb;--card:#fff;--text:#172033;--muted:#687085;--line:#e5e8f0;--brand:#6557e8;--brand2:#16a6a1;--good:#138a5b;--bad:#d93848;--code-bg:#f0f2f8;--shadow:0 12px 36px rgba(32,37,63,.08)}
    [data-theme="dark"]{--bg:#10121a;--card:#191c27;--text:#edf0f7;--muted:#9ba4b8;--line:#2d3242;--brand:#978cff;--brand2:#3bd1c9;--good:#42d397;--bad:#f87171;--code-bg:#121520;--shadow:0 14px 40px rgba(0,0,0,.32)}
    *{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--bg);color:var(--text);font:16px/1.65 Inter,ui-sans-serif,system-ui,-apple-system,sans-serif}button,input,textarea{font:inherit}button{cursor:pointer}
    a{color:var(--brand);text-decoration:none}a:hover{text-decoration:underline}
    .shell{width:min(1160px,calc(100% - 32px));margin:auto}.hero{padding:52px 0 22px;background:radial-gradient(circle at 10% 0,rgba(101,87,232,.16),transparent 36%),radial-gradient(circle at 88% 12%,rgba(22,166,161,.14),transparent 32%)}
    .topbar{display:flex;justify-content:space-between;gap:16px;align-items:center}.brand{font-weight:800;letter-spacing:-.02em;color:var(--text)}.brand span{color:var(--brand)}.actions{display:flex;gap:8px;flex-wrap:wrap}.icon-btn,.action{border:1px solid var(--line);background:var(--card);color:var(--text);border-radius:11px;padding:8px 13px}.action:hover,.icon-btn:hover{border-color:var(--brand)}.action.primary{border-color:var(--brand);background:var(--brand);color:#fff}.action.good{border-color:var(--good);background:color-mix(in srgb,var(--good) 14%,var(--card));color:var(--good)}.action.bad{border-color:var(--bad);background:color-mix(in srgb,var(--bad) 12%,var(--card));color:var(--bad)}.action.small{padding:5px 10px;font-size:.84rem;border-radius:999px}.action.active-chip{border-color:var(--brand);background:color-mix(in srgb,var(--brand) 14%,var(--card));color:var(--brand);font-weight:600}
    h1{font-size:clamp(2.1rem,5.5vw,4.1rem);line-height:1.05;max-width:920px;margin:44px 0 16px;letter-spacing:-.045em}.subtitle{color:var(--muted);max-width:780px;font-size:1.05rem}.subtitle code{background:var(--code-bg);padding:1px 6px;border-radius:6px;font-size:.88em;color:var(--text)}.meta{display:flex;gap:8px;flex-wrap:wrap;margin-top:20px}.pill{background:var(--card);border:1px solid var(--line);padding:5px 11px;border-radius:999px;color:var(--muted);font-size:.85rem}
    .stats{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:26px 0}.stat{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px 18px;box-shadow:var(--shadow)}.stat strong{display:block;font-size:1.6rem;line-height:1.1}.stat span{color:var(--muted);font-size:.85rem}
    .toolbar{position:sticky;top:0;z-index:5;background:color-mix(in srgb,var(--bg) 90%,transparent);backdrop-filter:blur(14px);border-bottom:1px solid var(--line);padding:11px 0}.toolbar-inner{display:flex;gap:10px;align-items:center}.tabs{display:flex;gap:6px;overflow:auto;flex:1;scrollbar-width:none}.tab{white-space:nowrap;border:0;background:transparent;color:var(--muted);padding:8px 12px;border-radius:10px;font-weight:500}.tab.active{background:var(--card);color:var(--brand);box-shadow:0 3px 12px rgba(0,0,0,.06);font-weight:700}.search-wrap{display:flex;align-items:center;gap:6px}.search{width:min(250px,30vw);border:1px solid var(--line);background:var(--card);color:var(--text);border-radius:11px;padding:8px 12px}.match-badge{font-size:.8rem;color:var(--brand);white-space:nowrap}
    main{padding:28px 0 70px}.panel{display:none}.panel.active{display:block}.card{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:clamp(18px,3vw,30px);box-shadow:var(--shadow);margin-bottom:16px}.card h2,.card h3{line-height:1.25;letter-spacing:-.02em}.prose{max-width:920px}.prose h2{margin-top:1.7em;padding-bottom:6px;border-bottom:1px solid var(--line)}.prose code{background:var(--code-bg);padding:2px 6px;border-radius:6px;font-size:.88em}.prose pre.code-block{background:var(--code-bg);border:1px solid var(--line);border-radius:12px;padding:14px 16px;overflow:auto;font-size:.86rem}.prose pre.code-block code{background:transparent;padding:0}.prose blockquote.quote{margin:12px 0;padding:10px 14px;border-left:3px solid var(--brand2);background:var(--bg);color:var(--muted);border-radius:0 10px 10px 0}.table-wrap{overflow-x:auto;margin:14px 0}
    .concept-grid,.glossary-grid,.exercise-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.concept{border-left:4px solid var(--brand)}.muted{color:var(--muted)}
    .filter-bar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;justify-content:space-between;margin-bottom:16px}.chips{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
    .quiz-card{max-width:840px;margin:auto}.quiz-head{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;color:var(--muted);font-size:.9rem}.options{display:grid;gap:10px;margin:18px 0}.option{display:flex;align-items:flex-start;gap:10px;width:100%;border:1px solid var(--line);background:var(--bg);color:var(--text);text-align:left;border-radius:12px;padding:12px 14px}.option:hover:not(:disabled){border-color:var(--brand)}.option:disabled{cursor:default}.option.correct{border-color:var(--good);background:color-mix(in srgb,var(--good) 14%,var(--card));font-weight:600}.option.wrong{border-color:var(--bad);background:color-mix(in srgb,var(--bad) 12%,var(--card))}.opt-key{display:inline-grid;place-items:center;min-width:24px;height:24px;border-radius:6px;background:var(--card);border:1px solid var(--line);font-size:.78rem;font-weight:700;color:var(--muted)}
    .open-input{width:100%;min-height:74px;border:1px solid var(--line);border-radius:12px;background:var(--bg);color:var(--text);padding:10px 12px;margin:12px 0;resize:vertical}
    .answer{display:none;border-left:4px solid var(--good);padding:14px 16px;background:color-mix(in srgb,var(--good) 9%,var(--card));border-radius:10px;margin-top:12px}.answer.show{display:block}.answer.wrong-box{border-left-color:var(--bad);background:color-mix(in srgb,var(--bad) 8%,var(--card))}.controls{display:flex;gap:8px;flex-wrap:wrap;margin-top:18px;align-items:center}.progress{height:7px;background:var(--line);border-radius:999px;overflow:hidden;margin:12px 0 20px}.progress>i{display:block;height:100%;background:linear-gradient(90deg,var(--brand),var(--brand2));transition:width .25s}.kbd-hint{font-size:.8rem;color:var(--muted);margin-top:14px}
    .flash-wrap{max-width:780px;margin:auto}.flashcard{min-height:310px;perspective:1000px;cursor:pointer}.flash-inner{min-height:310px;position:relative;transition:transform .45s;transform-style:preserve-3d}.flashcard.flipped .flash-inner{transform:rotateY(180deg)}.face{position:absolute;inset:0;display:grid;place-items:center;text-align:center;padding:32px;background:var(--card);border:1px solid var(--line);border-radius:22px;backface-visibility:hidden;box-shadow:var(--shadow);font-size:clamp(1.1rem,2.4vw,1.65rem);overflow:auto}.back{transform:rotateY(180deg);border-color:var(--brand2);font-size:clamp(1rem,1.9vw,1.25rem)}
    .tag{display:inline-block;padding:3px 9px;border-radius:999px;background:color-mix(in srgb,var(--brand) 12%,var(--card));color:var(--brand);font-size:.78rem;margin:2px}.source{display:block;margin-top:12px;padding:10px 12px;border-left:3px solid var(--brand2);background:var(--bg);color:var(--muted);font-size:.82rem;text-align:left;border-radius:0 8px 8px 0}.empty{text-align:center;color:var(--muted);padding:46px}.footer{text-align:center;color:var(--muted);padding:32px;border-top:1px solid var(--line);font-size:.9rem}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:9px 10px;border-bottom:1px solid var(--line);vertical-align:top}th{color:var(--muted);font-size:.82rem;text-transform:uppercase;background:color-mix(in srgb,var(--bg) 60%,var(--card))}
    @media(max-width:760px){.stats{grid-template-columns:repeat(2,1fr)}.concept-grid,.glossary-grid,.exercise-grid{grid-template-columns:1fr}.search{width:130px}.hero{padding-top:26px}h1{margin-top:28px}.topbar{align-items:flex-start}.hide-mobile{display:none}}
    @media print{.toolbar,.actions,.controls,.filter-bar,.kbd-hint,.footer{display:none!important}.panel{display:block!important}.card{box-shadow:none;break-inside:avoid}.flashcard,.flash-inner{min-height:auto;height:auto}.face{position:relative;min-height:110px}.back{transform:none;margin-top:8px}.flash-inner{transform:none!important}}
  </style>
</head>
<body>
  <header class="hero"><div class="shell">
    <div class="topbar">
      <a class="brand" href="https://github.com/SYuan03/Skill-Anything" target="_blank" rel="noopener noreferrer">Skill<span>Anything</span></a>
      <div class="actions"><button class="icon-btn" id="theme" aria-label="Toggle theme">◐</button><button class="action hide-mobile" id="download">↓ JSON</button><button class="action" onclick="window.print()">Print</button></div>
    </div>
    <h1 id="title"></h1><p class="subtitle" id="summary"></p><div class="meta" id="meta"></div><div class="stats" id="stats"></div>
  </div></header>
  <nav class="toolbar"><div class="shell toolbar-inner"><div class="tabs" id="tabs"></div><div class="search-wrap"><input class="search" id="search" type="search" placeholder="Search this pack…" aria-label="Search"><span class="match-badge" id="match-badge"></span></div></div></nav>
  <main class="shell">
    <section class="panel active" data-panel="overview"><div class="card prose searchable" id="overview"></div></section>
    <section class="panel" data-panel="notes"><div class="card prose searchable" id="notes"></div></section>
    <section class="panel" data-panel="concepts"><div class="concept-grid" id="concepts"></div></section>
    <section class="panel" data-panel="glossary"><div class="glossary-grid" id="glossary"></div></section>
    <section class="panel" data-panel="quiz"><div id="quiz"></div></section>
    <section class="panel" data-panel="cards"><div id="cards"></div></section>
    <section class="panel" data-panel="exercises"><div class="exercise-grid" id="exercises"></div></section>
  </main>
  <footer class="footer">Generated __GENERATED_DATE__ with <a href="https://github.com/SYuan03/Skill-Anything" target="_blank" rel="noopener noreferrer"><strong>Skill-Anything</strong></a> · works 100% offline</footer>
  <script id="pack-data" type="application/json">__PACK_JSON__</script>
  <script>
  (()=>{'use strict';
    const p=JSON.parse(document.getElementById('pack-data').textContent), $=s=>document.querySelector(s);
    const store={get:(k,d)=>{try{return localStorage.getItem(k)??d}catch{return d}},set:(k,v)=>{try{localStorage.setItem(k,v)}catch{}}};
    const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    const inline=s=>{let t=esc(s);t=t.replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g,'<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');t=t.replace(/`([^`]+)`/g,'<code>$1</code>');t=t.replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>');t=t.replace(/(^|[^*])\*([^*]+)\*(?!\*)/g,'$1<em>$2</em>');return t};
    const cite=s=>s&&s.excerpt?`<small class="source">Source: ${esc(s.section)}${s.locator?' · '+esc(s.locator):''}<br>“${esc(s.excerpt)}”</small>`:'';
    function splitTableRow(line){const cells=[];let cur='',bs=false;const trimmed=line.trim().replace(/^\|/,'').replace(/\|$/,'');for(const ch of trimmed){if(bs){cur+=ch;bs=false}else if(ch==='\\'){bs=true}else if(ch==='|'){cells.push(cur.trim());cur=''}else{cur+=ch}}cells.push(cur.trim());return cells}
    function md(src){const lines=String(src||'').split('\n');let out='',listType='',inCode=false,codeLines=[];const closeList=()=>{if(listType){out+=`</${listType}>`;listType=''}};for(let i=0;i<lines.length;i++){const raw=lines[i],line=raw.trimEnd(),tr=line.trim();if(tr.startsWith('```')){closeList();if(!inCode){inCode=true;codeLines=[]}else{out+=`<pre class="code-block"><code>${esc(codeLines.join('\n'))}</code></pre>`;inCode=false}continue}if(inCode){codeLines.push(raw);continue}if(!tr){closeList();continue}if(/^\|.+\|$/.test(tr)&&i+1<lines.length&&/^\|[\s:|-]+\|$/.test(lines[i+1].trim())){closeList();const headers=splitTableRow(tr);i+=2;let rows='';while(i<lines.length&&/^\|.+\|$/.test(lines[i].trim())){rows+='<tr>'+splitTableRow(lines[i]).map(c=>`<td>${inline(c)}</td>`).join('')+'</tr>';i++}i--;out+=`<div class="table-wrap"><table><thead><tr>${headers.map(h=>`<th>${inline(h)}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table></div>`;continue}if(/^#{1,4} /.test(tr)){closeList();const n=tr.match(/^#+/)[0].length;out+=`<h${n}>${inline(tr.slice(n+1))}</h${n}>`;continue}if(/^> ?/.test(tr)){closeList();out+=`<blockquote class="quote">${inline(tr.replace(/^> ?/,''))}</blockquote>`;continue}if(/^[-*] /.test(tr)){if(listType!=='ul'){closeList();out+='<ul>';listType='ul'}out+=`<li>${inline(tr.slice(2))}</li>`;continue}if(/^\d+\. /.test(tr)){if(listType!=='ol'){closeList();out+='<ol>';listType='ol'}out+=`<li>${inline(tr.replace(/^\d+\. /,''))}</li>`;continue}closeList();out+=`<p>${inline(tr)}</p>`}if(inCode){out+=`<pre class="code-block"><code>${esc(codeLines.join('\n'))}</code></pre>`}closeList();return out}
    document.title=p.title+' · Skill-Anything';$('#title').textContent=p.title;$('#summary').innerHTML=inline((p.summary||'A portable interactive study pack.').split(/\n\s*\n/)[0]);
    const counts=[['Concepts',(p.key_concepts||[]).length],['Questions',(p.quiz_questions||[]).length],['Flashcards',(p.flashcards||[]).length],['Exercises',(p.practice_exercises||[]).length]];
    $('#stats').innerHTML=counts.map(([k,v])=>`<div class="stat"><strong>${v}</strong><span>${k}</span></div>`).join('');
    const allInteractive=[...(p.quiz_questions||[]),...(p.flashcards||[]),...(p.practice_exercises||[])],citedItems=allInteractive.filter(x=>x&&x.source&&x.source.excerpt).length,metaPills=[p.source_type,p.source_ref];
    if(citedItems)metaPills.push(`Verified citations: ${citedItems}/${allInteractive.length}`);
    $('#meta').innerHTML=metaPills.filter(Boolean).map(x=>`<span class="pill">${esc(x)}</span>`).join('');
    const tabs=[['overview','Overview'],['notes','Notes'],['concepts','Concepts'],['glossary','Glossary'],['quiz','Quiz'],['cards','Flashcards'],['exercises','Exercises']];
    $('#tabs').innerHTML=tabs.map((t,i)=>`<button class="tab ${i?'':'active'}" data-tab="${t[0]}">${t[1]}</button>`).join('');
    const outline=(p.timeline||[]).length?'<h2>Outline</h2><div class="table-wrap"><table><thead><tr><th>Position</th><th>Topic</th><th>Summary</th></tr></thead><tbody>'+p.timeline.map(x=>`<tr><td><code>${esc(x.position)}</code></td><td><strong>${esc(x.title)}</strong></td><td>${inline(x.summary)}</td></tr>`).join('')+'</tbody></table></div>':'';
    const pathLabels={prerequisites:'Prerequisites',next_steps:'Next Steps',resources:'Resources'},learning=Object.entries(p.learning_path||{}).filter(([,v])=>v&&v.length).map(([k,v])=>`<h3>${esc(pathLabels[k]||k)}</h3><ul>${v.map(x=>`<li>${inline(x)}</li>`).join('')}</ul>`).join('');
    $('#overview').innerHTML=`<h2>Overview</h2>${md(p.summary)}${outline}${p.cheat_sheet?'<h2>Cheat Sheet</h2>'+md(p.cheat_sheet):''}${(p.takeaways||[]).length?'<h2>Takeaways</h2><ul>'+p.takeaways.map(x=>`<li>${inline(x)}</li>`).join('')+'</ul>':''}${learning?'<h2>Learning Path</h2>'+learning:''}`;
    $('#notes').innerHTML=`<h2>Detailed Notes</h2>${md(p.detailed_notes)||'<p class="muted">No detailed notes in this pack.</p>'}`;
    const empty=t=>`<div class="card empty">No ${t} in this pack.</div>`;
    $('#concepts').innerHTML=(p.key_concepts||[]).map((x,i)=>`<article class="card concept searchable"><span class="muted">${String(i+1).padStart(2,'0')}</span><p>${inline(x)}</p></article>`).join('')||empty('concepts');
    $('#glossary').innerHTML=(p.glossary||[]).map(g=>`<article class="card searchable"><h3>${esc(g.term)}</h3><p>${inline(g.definition)}</p>${(g.related_terms||[]).map(t=>`<span class="tag">${esc(t)}</span>`).join('')}</article>`).join('')||empty('glossary entries');
    $('#exercises').innerHTML=(p.practice_exercises||[]).map((e,i)=>`<article class="card searchable"><div class="muted">Exercise ${i+1} · ${esc(e.difficulty||'')}</div><h3>${esc(e.title)}</h3>${md(e.description)}${(e.hints||[]).length?'<details><summary>Hints</summary><ul>'+e.hints.map(x=>`<li>${inline(x)}</li>`).join('')+'</ul></details>':''}${e.solution?`<details><summary>Solution</summary>${md(e.solution)}</details>`:''}${cite(e.source)}</article>`).join('')||empty('exercises');
    const quizKey='sa:v2:'+p.title+':quiz';let qState={answers:{},missed:[]};try{const s=JSON.parse(store.get(quizKey,'{}'));if(s&&typeof s==='object')qState={answers:s.answers||{},missed:s.missed||[]}}catch{}const saveQ=()=>store.set(quizKey,JSON.stringify(qState));
    let qDiff='all',qMissedOnly=false,qi=0;const allQ=(p.quiz_questions||[]).map((q,idx)=>Object.assign({},q,{_idx:idx}));
    function optionMatchesAnswer(opt,ans){const o=String(opt||'').trim().toLowerCase(),a=String(ans||'').trim().toLowerCase();if(!o||!a)return false;if(o===a)return true;const ol=o.match(/^([a-d])(?:[.)]|\s)/),al=a.match(/^([a-d])(?:[.)]|\s*$)/);if(ol&&al&&ol[1]===al[1])return true;return o.replace(/^[a-d][.)]\s*/,'')===a.replace(/^[a-d][.)]\s*/,'')}
    function filteredQuestions(){return allQ.filter(q=>(qDiff==='all'||String(q.difficulty||'').toLowerCase()===qDiff)&&(!qMissedOnly||qState.missed.includes(q._idx)))}
    function renderQuiz(){if(!allQ.length){$('#quiz').innerHTML=empty('quiz questions');return}const list=filteredQuestions(),answeredIds=Object.keys(qState.answers),correctCount=answeredIds.filter(id=>qState.answers[id]&&qState.answers[id].correct).length,pctScore=answeredIds.length?Math.round(correctCount/answeredIds.length*100):0;const filterHtml=`<div class="quiz-card"><div class="filter-bar"><div class="chips">${['all','easy','medium','hard'].map(d=>`<button class="action small ${qDiff===d?'active-chip':''}" data-qdiff="${d}">${d==='all'?'All':d[0].toUpperCase()+d.slice(1)}</button>`).join('')}<button class="action small ${qMissedOnly?'active-chip':''}" id="q-missed-btn">Missed (${qState.missed.length})</button></div><div class="chips"><span class="pill">Score: ${correctCount}/${answeredIds.length} (${pctScore}%)</span><button class="action small" id="q-reset">Reset</button></div></div>`;if(!list.length){$('#quiz').innerHTML=filterHtml+`<div class="card empty">No questions match this filter.</div></div>`;bindQuizFilters();return}qi=((qi%list.length)+list.length)%list.length;const q=list[qi],prev=qState.answers[q._idx],opts=(q.options&&q.options.length)?q.options:(q.type==='true_false'?['A. True','B. False']:[]),hasOpts=opts.length>0,progPct=Math.round((answeredIds.length/allQ.length)*100);const bodyHtml=hasOpts?`<div class="options">${opts.map((o,idx)=>{let cls='option';if(prev){if(optionMatchesAnswer(o,q.answer))cls+=' correct';else if(prev.picked===idx&&!prev.correct)cls+=' wrong'}return `<button class="${cls}" data-opt="${idx}" ${prev?'disabled':''}><span class="opt-key">${idx+1}</span><span>${inline(o)}</span></button>`}).join('')}</div>`:`<textarea class="open-input" id="open-ans" placeholder="Type your answer here before revealing…">${prev&&prev.text?esc(prev.text):''}</textarea>`;const ansCls=prev?`answer show ${prev.correct===false?'wrong-box':''}`:'answer';const statusLabel=prev?(prev.correct?'✓ Correct':'✗ Needs review'):'Reference Answer';$('#quiz').innerHTML=filterHtml+`<div class="card"><div class="quiz-head"><span>Question ${qi+1} / ${list.length}</span><span>${esc(q.difficulty)} · ${esc(q.type)}</span></div><div class="progress"><i style="width:${progPct}%"></i></div><h2>${inline(q.question)}</h2>${bodyHtml}<div class="${ansCls}" id="answer"><strong>${statusLabel}:</strong> ${inline(q.answer)}<p>${inline(q.explanation||'')}</p>${cite(q.source)}</div><div class="controls"><button class="action" id="qprev">← Prev</button>${!hasOpts&&!prev?'<button class="action primary" id="reveal">Reveal Answer</button>':''}${!hasOpts?'<button class="action good" id="mark-ok">I got it right</button><button class="action bad" id="mark-miss">Need review</button>':''}<button class="action primary" id="qnext">Next →</button></div><div class="kbd-hint">Shortcuts: ${hasOpts?'1–'+opts.length+' answer · ':''}← / → navigate</div></div></div>`;bindQuizFilters();document.querySelectorAll('[data-opt]').forEach(btn=>{btn.onclick=()=>{const idx=Number(btn.dataset.opt),ok=optionMatchesAnswer(opts[idx],q.answer);qState.answers[q._idx]={picked:idx,correct:ok};if(ok)qState.missed=qState.missed.filter(x=>x!==q._idx);else if(!qState.missed.includes(q._idx))qState.missed.push(q._idx);saveQ();renderQuiz()}});const rev=$('#reveal');if(rev)rev.onclick=()=>$('#answer').classList.add('show');const okBtn=$('#mark-ok');if(okBtn)okBtn.onclick=()=>{qState.answers[q._idx]={text:($('#open-ans')&&$('#open-ans').value)||'',correct:true};qState.missed=qState.missed.filter(x=>x!==q._idx);saveQ();qi++;renderQuiz()};const missBtn=$('#mark-miss');if(missBtn)missBtn.onclick=()=>{qState.answers[q._idx]={text:($('#open-ans')&&$('#open-ans').value)||'',correct:false};if(!qState.missed.includes(q._idx))qState.missed.push(q._idx);saveQ();renderQuiz()};$('#qprev').onclick=()=>{qi--;renderQuiz()};$('#qnext').onclick=()=>{qi++;renderQuiz()}}
    function bindQuizFilters(){document.querySelectorAll('[data-qdiff]').forEach(b=>b.onclick=()=>{qDiff=b.dataset.qdiff;qi=0;renderQuiz()});const m=$('#q-missed-btn');if(m)m.onclick=()=>{qMissedOnly=!qMissedOnly;qi=0;renderQuiz()};const r=$('#q-reset');if(r)r.onclick=()=>{qState={answers:{},missed:[]};qMissedOnly=false;qi=0;saveQ();renderQuiz()}}
    renderQuiz();
    const cardKey='sa:v2:'+p.title+':cards';let cRatings={};try{const s=JSON.parse(store.get(cardKey,'{}'));if(s&&typeof s==='object')cRatings=s}catch{}const saveC=()=>store.set(cardKey,JSON.stringify(cRatings));
    const allCards=(p.flashcards||[]).map((c,idx)=>Object.assign({},c,{_idx:idx})),allTags=[...new Set(allCards.flatMap(c=>c.tags||[]))].slice(0,10);let cTag='all',cDueOnly=false,ci=0,cardOrder=allCards.map(c=>c._idx);
    function filteredCards(){return cardOrder.map(id=>allCards[id]).filter(c=>(cTag==='all'||(c.tags||[]).includes(cTag))&&(!cDueOnly||cRatings[c._idx]!=='mastered'))}
    function renderCards(){if(!allCards.length){$('#cards').innerHTML=empty('flashcards');return}const list=filteredCards(),masteredCount=allCards.filter(c=>cRatings[c._idx]==='mastered').length,pct=Math.round((masteredCount/allCards.length)*100);const headerHtml=`<div class="flash-wrap"><div class="filter-bar"><div class="chips"><button class="action small ${cTag==='all'?'active-chip':''}" data-ctag="all">All (${allCards.length})</button>${allTags.map(t=>`<button class="action small ${cTag===t?'active-chip':''}" data-ctag="${esc(t)}">#${esc(t)}</button>`).join('')}</div><div class="chips"><button class="action small ${cDueOnly?'active-chip':''}" id="c-due-btn">Due (${allCards.length-masteredCount})</button><button class="action small" id="c-shuffle">Shuffle</button></div></div>`;if(!list.length){$('#cards').innerHTML=headerHtml+`<div class="card empty">All cards in this filter are mastered!</div></div>`;bindCardFilters();return}ci=((ci%list.length)+list.length)%list.length;const c=list[ci],rating=cRatings[c._idx]||'';$('#cards').innerHTML=headerHtml+`<div class="quiz-head"><span>Card ${ci+1} / ${list.length}</span><span>${masteredCount}/${allCards.length} mastered (${pct}%)</span></div><div class="progress"><i style="width:${pct}%"></i></div><div class="flashcard" id="flash"><div class="flash-inner"><div class="face front"><div><div class="muted" style="font-size:.82rem;margin-bottom:10px">Click or press Space to flip</div>${inline(c.front)}</div></div><div class="face back"><div>${inline(c.back)}${cite(c.source)}</div></div></div></div><div class="controls"><button class="action" id="prev">← Prev</button><button class="action primary" id="flip">Flip</button><button class="action bad ${rating==='again'?'active-chip':''}" data-rate="again">1 · Again</button><button class="action ${rating==='good'?'active-chip':''}" data-rate="good">2 · Good</button><button class="action good ${rating==='mastered'?'active-chip':''}" data-rate="mastered">3 · Mastered</button><button class="action" id="next">Next →</button></div><div style="margin-top:10px">${(c.tags||[]).map(t=>`<span class="tag">#${esc(t)}</span>`).join('')}</div><div class="kbd-hint">Shortcuts: Space flip · 1/2/3 rate · ← / → navigate</div></div>`;bindCardFilters();const flip=()=>$('#flash').classList.toggle('flipped');$('#flash').onclick=flip;$('#flip').onclick=flip;$('#prev').onclick=()=>{ci--;renderCards()};$('#next').onclick=()=>{ci++;renderCards()};document.querySelectorAll('[data-rate]').forEach(b=>b.onclick=()=>{cRatings[c._idx]=b.dataset.rate;saveC();ci++;renderCards()})}
    function bindCardFilters(){document.querySelectorAll('[data-ctag]').forEach(b=>b.onclick=()=>{cTag=b.dataset.ctag;ci=0;renderCards()});const d=$('#c-due-btn');if(d)d.onclick=()=>{cDueOnly=!cDueOnly;ci=0;renderCards()};const s=$('#c-shuffle');if(s)s.onclick=()=>{for(let i=cardOrder.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[cardOrder[i],cardOrder[j]]=[cardOrder[j],cardOrder[i]]}ci=0;renderCards()}}
    renderCards();
    let activeTab='overview';document.addEventListener('click',e=>{const b=e.target.closest('[data-tab]');if(!b)return;activeTab=b.dataset.tab;document.querySelectorAll('.tab,.panel').forEach(x=>x.classList.remove('active'));b.classList.add('active');$(`[data-panel="${activeTab}"]`).classList.add('active')});
    document.addEventListener('keydown',e=>{if(['INPUT','TEXTAREA'].includes(document.activeElement.tagName))return;if(activeTab==='quiz'){if(e.key==='ArrowRight'){qi++;renderQuiz()}else if(e.key==='ArrowLeft'){qi--;renderQuiz()}else if(/^[1-4]$/.test(e.key)){const opt=document.querySelector(`[data-opt="${Number(e.key)-1}"]`);if(opt&&!opt.disabled)opt.click()}}else if(activeTab==='cards'){if(e.code==='Space'){e.preventDefault();const fl=$('#flash');if(fl)fl.classList.toggle('flipped')}else if(e.key==='ArrowRight'){ci++;renderCards()}else if(e.key==='ArrowLeft'){ci--;renderCards()}else if(e.key==='1'){const b=document.querySelector('[data-rate="again"]');if(b)b.click()}else if(e.key==='2'){const b=document.querySelector('[data-rate="good"]');if(b)b.click()}else if(e.key==='3'){const b=document.querySelector('[data-rate="mastered"]');if(b)b.click()}}});
    $('#search').addEventListener('input',e=>{const q=e.target.value.trim().toLowerCase();let shown=0,total=0;document.querySelectorAll('.searchable').forEach(x=>{total++;const ok=!q||x.textContent.toLowerCase().includes(q);x.style.display=ok?'':'none';if(ok)shown++});$('#match-badge').textContent=q?`${shown}/${total} matched`:''});
    const saved=store.get('sa-theme','');if(saved)document.documentElement.dataset.theme=saved;$('#theme').onclick=()=>{const v=document.documentElement.dataset.theme==='dark'?'light':'dark';document.documentElement.dataset.theme=v;store.set('sa-theme',v)};
    $('#download').onclick=()=>{const b=new Blob([JSON.stringify(p,null,2)],{type:'application/json'}),a=document.createElement('a');a.href=URL.createObjectURL(b);a.download=(p.title||'study-pack').toLowerCase().replace(/[^a-z0-9]+/g,'-')+'.json';a.click();URL.revokeObjectURL(a.href)};
  })();
  </script>
</body>
</html>'''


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
