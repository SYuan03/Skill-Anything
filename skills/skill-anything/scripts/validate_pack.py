#!/usr/bin/env python3
"""Validate and audit a Skill-Anything study pack (.yaml/.json) or exported SKILL.md directory.

Supports deterministic verbatim-quote verification against extracted source sections
(--source-sections + --strict) so hallucinated items are caught before delivery.

Pure local validation — zero network access, zero environment variable reads.

Usage:
    python scripts/validate_pack.py output/my-topic.json
    python scripts/validate_pack.py output/my-topic.json --source-sections sections.json --strict
    python scripts/validate_pack.py output/my-topic/
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def _normalize(value: str) -> str:
    return " ".join(str(value).split()).strip()


def _load_structured(path: Path) -> Any:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        return json.loads(text)
    import yaml  # type: ignore[import-not-found]

    return yaml.safe_load(text)


def _load_source_corpus(sections_path: Path | None) -> str:
    if sections_path is None:
        return ""
    data = _load_structured(sections_path)
    if isinstance(data, dict) and isinstance(data.get("sections"), list):
        parts = [str(s.get("content", "")) for s in data["sections"] if isinstance(s, dict)]
        return _normalize("\n\n".join(parts)).casefold()
    return _normalize(str(data)).casefold()


def validate_study_pack_file(
    path: Path,
    *,
    source_sections: Path | None = None,
    strict: bool = False,
) -> tuple[list[str], list[str], dict[str, Any]]:
    errors: list[str] = []
    warnings: list[str] = []

    try:
        data = _load_structured(path)
    except Exception as exc:
        return [f"Failed to parse {path}: {exc}"], warnings, {}

    if not isinstance(data, dict):
        return ["Top-level study pack must be an object/mapping."], warnings, {}

    for req in ("title", "summary"):
        if not str(data.get(req, "")).strip():
            errors.append(f"Missing required field: '{req}'")

    if not data.get("key_concepts"):
        warnings.append("No key_concepts present.")
    if not data.get("detailed_notes"):
        warnings.append("No detailed_notes present.")

    corpus = _load_source_corpus(source_sections)
    total_interactive = 0
    cited_items = 0
    verified_quotes = 0

    def check_citation(label: str, item: dict[str, Any]) -> None:
        nonlocal cited_items, verified_quotes
        src = item.get("source")
        excerpt = ""
        if isinstance(src, dict):
            excerpt = _normalize(str(src.get("excerpt", "")))
        if not excerpt:
            if strict:
                errors.append(f"{label} is missing source.excerpt citation")
            else:
                warnings.append(f"{label} has no source.excerpt citation")
            return
        cited_items += 1
        if corpus:
            if excerpt.casefold() in corpus:
                verified_quotes += 1
            else:
                msg = f"{label} source.excerpt was not found verbatim in extracted source sections"
                if strict:
                    errors.append(msg)
                else:
                    warnings.append(msg)

    seen_q: set[str] = set()
    for i, q in enumerate(data.get("quiz_questions") or []):
        total_interactive += 1
        if not isinstance(q, dict):
            errors.append(f"quiz_questions[{i}] must be an object")
            continue
        for k in ("question", "answer"):
            if not str(q.get(k, "")).strip():
                errors.append(f"quiz_questions[{i}] missing '{k}'")
        qkey = _normalize(str(q.get("question", ""))).casefold()
        if qkey and qkey in seen_q:
            warnings.append(f"quiz_questions[{i}] duplicates an earlier question")
        seen_q.add(qkey)
        qtype = str(q.get("type", "multiple_choice"))
        if qtype in {"multiple_choice", "scenario"}:
            opts = [str(o).strip() for o in (q.get("options") or []) if str(o).strip()]
            if len(opts) != 4 or len({o.casefold() for o in opts}) != 4:
                errors.append(f"quiz_questions[{i}] ({qtype}) must have 4 distinct options")
        if qtype == "true_false" and str(q.get("answer", "")).strip().casefold() not in {"true", "false"}:
            errors.append(f"quiz_questions[{i}] (true_false) answer must be 'True' or 'False'")
        check_citation(f"quiz_questions[{i}]", q)

    seen_cards: set[str] = set()
    for i, c in enumerate(data.get("flashcards") or []):
        total_interactive += 1
        if not isinstance(c, dict):
            errors.append(f"flashcards[{i}] must be an object")
            continue
        for k in ("front", "back"):
            if not str(c.get(k, "")).strip():
                errors.append(f"flashcards[{i}] missing '{k}'")
        ckey = _normalize(str(c.get("front", ""))).casefold()
        if ckey and ckey in seen_cards:
            warnings.append(f"flashcards[{i}] duplicates an earlier flashcard")
        seen_cards.add(ckey)
        check_citation(f"flashcards[{i}]", c)

    for i, ex in enumerate(data.get("practice_exercises") or []):
        total_interactive += 1
        if not isinstance(ex, dict):
            errors.append(f"practice_exercises[{i}] must be an object")
            continue
        for k in ("title", "description"):
            if not str(ex.get(k, "")).strip():
                errors.append(f"practice_exercises[{i}] missing '{k}'")
        check_citation(f"practice_exercises[{i}]", ex)

    metrics = {
        "interactive_items": total_interactive,
        "cited_items": cited_items,
        "citation_coverage": round(cited_items / total_interactive, 4) if total_interactive else 0.0,
        "verified_quotes": verified_quotes if corpus else None,
    }
    return errors, warnings, metrics


def validate_skill_dir(root: Path) -> tuple[list[str], list[str], dict[str, Any]]:
    errors: list[str] = []
    warnings: list[str] = []

    skill_md = root / "SKILL.md"
    if not skill_md.exists():
        return [f"Missing SKILL.md in {root}"], warnings, {}

    content = skill_md.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", content, flags=re.DOTALL)
    if not m:
        errors.append("SKILL.md is missing valid YAML frontmatter (--- ... ---).")
        return errors, warnings, {}

    raw_fm = m.group(1)
    try:
        import yaml  # type: ignore[import-not-found]

        fm = yaml.safe_load(raw_fm) or {}
    except ImportError:
        fm = {}
        for line in raw_fm.splitlines():
            if ":" in line and not line.startswith(" "):
                k, v = line.split(":", 1)
                fm[k.strip()] = v.strip().strip('"').strip("'")
    except Exception as exc:
        return [f"Invalid YAML frontmatter: {exc}"], warnings, {}

    name = str(fm.get("name", "")).strip()
    desc = str(fm.get("description", "")).strip()
    if not name:
        errors.append("Frontmatter missing 'name'.")
    elif len(name) > 64 or not NAME_RE.match(name):
        errors.append(
            f"Frontmatter 'name' ({name!r}) must be <=64 chars, lowercase alphanumeric and single hyphens."
        )
    elif root.name != name:
        warnings.append(f"Directory name '{root.name}' differs from frontmatter name '{name}'.")

    if not desc:
        errors.append("Frontmatter missing 'description'.")
    elif len(desc) > 1024:
        errors.append(f"Frontmatter 'description' exceeds 1024 chars ({len(desc)}).")

    refs: set[str] = set()
    refs.update(re.findall(r"`((?:references|assets|scripts)/[^`\s]+)`", content))
    refs.update(re.findall(r"\]\(((?:references|assets|scripts)/[^)\s]+)\)", content))
    for rel in sorted(refs):
        if not (root / rel).exists():
            errors.append(f"Referenced file does not exist: {rel}")

    return errors, warnings, {"skill_name": name, "checked_references": len(refs)}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate and audit a Skill-Anything study pack or exported SKILL.md directory."
    )
    parser.add_argument("target", type=Path, help="Path to study pack (.yaml/.json) or skill directory")
    parser.add_argument(
        "--source-sections",
        type=Path,
        help="Optional sections.json from extract_source.py for verbatim quote verification",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail when interactive items lack verified verbatim source citations",
    )
    parser.add_argument("--json", action="store_true", help="Print report as JSON")
    args = parser.parse_args()

    target = args.target
    if not target.exists():
        print(f"Error: Target not found: {target}", file=sys.stderr)
        return 1

    if target.is_dir():
        errors, warnings, metrics = validate_skill_dir(target)
    elif target.name == "SKILL.md":
        errors, warnings, metrics = validate_skill_dir(target.parent)
    else:
        errors, warnings, metrics = validate_study_pack_file(
            target, source_sections=args.source_sections, strict=args.strict
        )

    if args.json:
        print(
            json.dumps(
                {"ok": not errors, "metrics": metrics, "errors": errors, "warnings": warnings},
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for w in warnings:
            print(f"WARNING: {w}")
        for e in errors:
            print(f"ERROR: {e}")
        if metrics:
            print(f"Metrics: {json.dumps(metrics, ensure_ascii=False)}")
        if errors:
            print(f"Validation failed with {len(errors)} error(s).")
        else:
            print("Validation passed with 0 errors.")

    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
