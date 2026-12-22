#!/usr/bin/env python3
"""Validate a generated study pack (.yaml/.json) or an exported SKILL.md directory.

Pure local validation — zero network access, zero environment variable reads.

Usage:
    python scripts/validate_pack.py output/my-topic.yaml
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


def _load_structured(path: Path) -> Any:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        return json.loads(text)
    import yaml  # type: ignore[import-not-found]

    return yaml.safe_load(text)


def validate_study_pack_file(path: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    try:
        data = _load_structured(path)
    except Exception as exc:
        return [f"Failed to parse {path}: {exc}"], warnings

    if not isinstance(data, dict):
        return ["Top-level study pack must be an object/mapping."], warnings

    for req in ("title", "summary"):
        if not str(data.get(req, "")).strip():
            errors.append(f"Missing required field: '{req}'")

    if not data.get("key_concepts"):
        warnings.append("No key_concepts present.")
    if not data.get("detailed_notes"):
        warnings.append("No detailed_notes present.")

    for i, q in enumerate(data.get("quiz_questions") or []):
        if not isinstance(q, dict):
            errors.append(f"quiz_questions[{i}] must be an object")
            continue
        for k in ("question", "answer"):
            if not str(q.get(k, "")).strip():
                errors.append(f"quiz_questions[{i}] missing '{k}'")

    for i, c in enumerate(data.get("flashcards") or []):
        if not isinstance(c, dict):
            errors.append(f"flashcards[{i}] must be an object")
            continue
        for k in ("front", "back"):
            if not str(c.get(k, "")).strip():
                errors.append(f"flashcards[{i}] missing '{k}'")

    for i, ex in enumerate(data.get("practice_exercises") or []):
        if not isinstance(ex, dict):
            errors.append(f"practice_exercises[{i}] must be an object")
            continue
        for k in ("title", "description"):
            if not str(ex.get(k, "")).strip():
                errors.append(f"practice_exercises[{i}] missing '{k}'")

    return errors, warnings


def validate_skill_dir(root: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    skill_md = root / "SKILL.md"
    if not skill_md.exists():
        return [f"Missing SKILL.md in {root}"], warnings

    content = skill_md.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", content, flags=re.DOTALL)
    if not m:
        errors.append("SKILL.md is missing valid YAML frontmatter (--- ... ---).")
        return errors, warnings

    raw_fm = m.group(1)
    try:
        import yaml  # type: ignore[import-not-found]

        fm = yaml.safe_load(raw_fm) or {}
    except ImportError:
        # Lightweight fallback when PyYAML is not installed.
        fm = {}
        for line in raw_fm.splitlines():
            if ":" in line and not line.startswith(" "):
                k, v = line.split(":", 1)
                fm[k.strip()] = v.strip().strip('"').strip("'")
    except Exception as exc:
        return [f"Invalid YAML frontmatter: {exc}"], warnings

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

    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate a Skill-Anything study pack file or exported SKILL.md directory."
    )
    parser.add_argument("target", type=Path, help="Path to study pack (.yaml/.json) or skill directory")
    args = parser.parse_args()

    target = args.target
    if not target.exists():
        print(f"Error: Target not found: {target}", file=sys.stderr)
        return 1

    if target.is_dir():
        errors, warnings = validate_skill_dir(target)
    elif target.name == "SKILL.md":
        errors, warnings = validate_skill_dir(target.parent)
    else:
        errors, warnings = validate_study_pack_file(target)

    for w in warnings:
        print(f"WARNING: {w}")
    for e in errors:
        print(f"ERROR: {e}")

    if errors:
        print(f"Validation failed with {len(errors)} error(s).")
        return 1

    print("Validation passed with 0 errors.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
