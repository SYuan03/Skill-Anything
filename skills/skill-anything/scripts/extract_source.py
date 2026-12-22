#!/usr/bin/env python3
"""Section-aware local source extractor for the Skill-Anything agent skill.

Extracts structured sections from local Markdown/text files, SRT/VTT subtitle
files, local PDFs (when pdfplumber/pymupdf/pypdf is installed), local code
repositories, or existing SKILL.md directories, and outputs clean JSON.

Pure local file reading — no network calls, no environment variable access,
no shell commands.

Usage:
    python scripts/extract_source.py path/to/notes.md
    python scripts/extract_source.py path/to/repo --output sections.json
    python scripts/extract_source.py path/to/book.pdf --max-chars 120000
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

DOC_PATTERNS = ("README*", "docs/*", "doc/*", "*.md", "*.mdx", "*.rst", "*.txt")
MANIFEST_FILES = {
    "pyproject.toml",
    "package.json",
    "requirements.txt",
    "go.mod",
    "Cargo.toml",
    "Dockerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
    "Makefile",
}
CODE_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rs",
    ".java", ".kt", ".cs", ".rb", ".php", ".swift", ".scala", ".sh",
}
IGNORED_DIRS = {
    ".git", ".github", ".idea", ".vscode", "__pycache__", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", "node_modules", "vendor", "dist", "build",
    "coverage", ".venv", "venv", "site-packages", "target", "out",
}
BINARY_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".pdf", ".zip", ".tar", ".gz",
    ".mp3", ".wav", ".mp4", ".mov", ".woff", ".woff2", ".ttf", ".ico",
}
PRIORITY_CODE_STEMS = {
    "main", "app", "index", "server", "client", "api",
    "cli", "engine", "core", "service", "router", "__init__",
}


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60].strip("-") or "study-pack"


def split_by_headings(text: str) -> list[tuple[str, str]]:
    heading_re = re.compile(r"^(#{1,4})\s+(.+)$", re.MULTILINE)
    matches = list(heading_re.finditer(text))
    if not matches:
        return [("", text.strip())] if text.strip() else []

    sections: list[tuple[str, str]] = []
    if matches[0].start() > 0:
        preamble = text[: matches[0].start()].strip()
        if preamble:
            sections.append(("Introduction", preamble))
    for i, m in enumerate(matches):
        heading = m.group(2).strip()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        if body:
            sections.append((heading, body))
    return sections


def extract_text_file(path: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    groups = split_by_headings(raw)
    sections = [
        {
            "id": f"sec-{i:03d}",
            "title": heading or f"Section {i}",
            "position": f"sec-{i:03d}",
            "chars": len(body),
            "content": body,
        }
        for i, (heading, body) in enumerate(groups, 1)
    ]
    return {
        "title": path.stem.replace("_", " ").replace("-", " ").title(),
        "source_type": "text",
        "source_ref": str(path),
        "slug": slugify(path.stem),
        "sections": sections,
    }


def _timestamp_to_seconds(ts: str) -> int:
    parts = ts.split(":")
    try:
        if len(parts) == 2:
            return int(parts[0]) * 60 + int(parts[1])
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
    except ValueError:
        return 0
    return 0


def _parse_srt(text: str) -> list[tuple[str, str]]:
    segments: list[tuple[str, str]] = []
    for block in re.split(r"\n\n+", text.strip()):
        lines = block.strip().splitlines()
        if len(lines) < 3:
            continue
        m = re.match(r"(\d{2}:\d{2}:\d{2})", lines[1])
        ts = m.group(1) if m else "00:00:00"
        content = re.sub(r"<[^>]+>", "", " ".join(lines[2:]).strip())
        if content:
            segments.append((ts, content))
    return segments


def _parse_vtt(text: str) -> list[tuple[str, str]]:
    lines = text.strip().splitlines()
    segments: list[tuple[str, str]] = []
    i = 0
    while i < len(lines):
        if "-->" in lines[i]:
            m = re.match(r"(\d{2}:\d{2}(?::\d{2})?)", lines[i].strip())
            ts = m.group(1) if m else "00:00"
            content_lines: list[str] = []
            i += 1
            while i < len(lines) and lines[i].strip() and "-->" not in lines[i]:
                cleaned = re.sub(r"<[^>]+>", "", lines[i].strip())
                if cleaned:
                    content_lines.append(cleaned)
                i += 1
            if content_lines:
                segments.append((ts, " ".join(content_lines)))
        else:
            i += 1
    return segments


def extract_subtitles(path: Path, bucket_seconds: int = 300) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    segs = _parse_srt(raw) if path.suffix.lower() == ".srt" else _parse_vtt(raw)

    sections: list[dict[str, Any]] = []
    bucket: list[tuple[int, str, str]] = []
    bucket_start = 0

    def flush() -> None:
        if not bucket:
            return
        idx = len(sections) + 1
        first_ts, last_ts = bucket[0][1], bucket[-1][1]
        body = "\n".join(text for _, _, text in bucket)
        sections.append({
            "id": f"sec-{idx:03d}",
            "title": f"{first_ts}–{last_ts}",
            "position": first_ts,
            "chars": len(body),
            "content": body,
        })

    for ts, text in segs:
        sec_t = _timestamp_to_seconds(ts)
        if bucket and sec_t - bucket_start >= bucket_seconds:
            flush()
            bucket = []
            bucket_start = sec_t
        elif not bucket:
            bucket_start = sec_t
        bucket.append((sec_t, ts, text))
    flush()

    return {
        "title": path.stem.replace("_", " ").replace("-", " ").title(),
        "source_type": "video",
        "source_ref": str(path),
        "slug": slugify(path.stem),
        "sections": sections,
    }


def extract_pdf(path: Path, pages_per_section: int = 15) -> dict[str, Any]:
    pages: list[tuple[int, str]] = []
    outline: list[tuple[str, int]] = []

    extracted = False
    try:
        import pdfplumber  # type: ignore[import-not-found]

        with pdfplumber.open(path) as pdf:
            for i, page in enumerate(pdf.pages, 1):
                txt = (page.extract_text() or "").strip()
                if txt:
                    pages.append((i, txt))
        extracted = True
    except ImportError:
        pass

    if not extracted:
        try:
            import fitz  # type: ignore[import-not-found]

            doc = fitz.open(path)
            try:
                for i, page in enumerate(doc, 1):
                    txt = page.get_text().strip()
                    if txt:
                        pages.append((i, txt))
                for level, title, page in doc.get_toc() or []:
                    if level == 1 and title and isinstance(page, int) and page >= 1:
                        outline.append((title.strip(), page))
            finally:
                doc.close()
            extracted = True
        except ImportError:
            pass

    if not extracted:
        try:
            from pypdf import PdfReader  # type: ignore[import-not-found]

            reader = PdfReader(path)
            for i, page in enumerate(reader.pages, 1):
                txt = (page.extract_text() or "").strip()
                if txt:
                    pages.append((i, txt))
            extracted = True
        except ImportError:
            pass

    if not extracted:
        raise ImportError(
            "No PDF backend installed (tried pdfplumber, pymupdf, pypdf). "
            "Read the PDF directly using your agent's built-in PDF reader or install pdfplumber."
        )

    page_map = dict(pages)
    sections: list[dict[str, Any]] = []
    if pages:
        first_p, last_p = pages[0][0], pages[-1][0]
        clean_outline = sorted(
            {p: t for t, p in outline if first_p <= p <= last_p}.items()
        )
        ranges: list[tuple[str, int, int]] = []
        if clean_outline:
            if clean_outline[0][0] > first_p:
                clean_outline.insert(0, (first_p, "Frontmatter"))
            for i, (start, title) in enumerate(clean_outline):
                end = clean_outline[i + 1][0] - 1 if i + 1 < len(clean_outline) else last_p
                ranges.append((title, start, max(start, end)))
        else:
            cursor = first_p
            while cursor <= last_p:
                end = min(cursor + pages_per_section - 1, last_p)
                ranges.append((f"Pages {cursor}-{end}", cursor, end))
                cursor = end + 1

        for title, start, end in ranges:
            body = "\n\n".join(page_map[p] for p in range(start, end + 1) if p in page_map).strip()
            if not body:
                continue
            idx = len(sections) + 1
            sections.append({
                "id": f"sec-{idx:03d}",
                "title": title,
                "position": f"pp.{start}-{end}",
                "chars": len(body),
                "content": body,
            })

    return {
        "title": path.stem.replace("_", " ").replace("-", " ").title(),
        "source_type": "pdf",
        "source_ref": str(path),
        "slug": slugify(path.stem),
        "sections": sections,
    }


def _classify_repo_path(rel_path: str) -> str:
    name = Path(rel_path).name
    if any(fnmatch.fnmatch(rel_path, pat) for pat in DOC_PATTERNS) or name.startswith("README"):
        return "docs"
    if name in MANIFEST_FILES:
        return "manifest"
    if Path(rel_path).suffix.lower() in CODE_EXTENSIONS:
        return "code"
    return "other"


def extract_repo(root: Path, max_chars_budget: int = 200_000) -> dict[str, Any]:
    candidates: list[dict[str, str]] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            d for d in dirnames if d not in IGNORED_DIRS and not d.startswith(".cache")
        ]
        for fname in filenames:
            if fname.startswith("."):
                continue
            fpath = Path(dirpath) / fname
            if fpath.suffix.lower() in BINARY_EXTENSIONS:
                continue
            rel = fpath.relative_to(root).as_posix()
            try:
                content = fpath.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            if content.strip():
                candidates.append({"path": rel, "content": content})

    docs = sorted(
        [c for c in candidates if _classify_repo_path(c["path"]) == "docs"],
        key=lambda c: (0 if Path(c["path"]).name.lower().startswith("readme") else 1, c["path"].count("/"), c["path"].lower()),
    )
    manifests = sorted(
        [c for c in candidates if _classify_repo_path(c["path"]) == "manifest"],
        key=lambda c: (c["path"].count("/"), c["path"].lower()),
    )
    code = sorted(
        [c for c in candidates if _classify_repo_path(c["path"]) == "code"],
        key=lambda c: (0 if Path(c["path"]).stem.lower() in PRIORITY_CODE_STEMS else 1, c["path"].count("/"), c["path"].lower()),
    )

    budgets = [
        (docs, int(max_chars_budget * 0.50)),
        (manifests, int(max_chars_budget * 0.15)),
        (code, max_chars_budget - int(max_chars_budget * 0.65)),
    ]
    selected: list[dict[str, str]] = []
    seen: set[str] = set()
    for group, budget in budgets:
        spent = 0
        for item in group:
            if item["path"] in seen:
                continue
            size = len(item["content"])
            if spent and spent + size > budget:
                continue
            seen.add(item["path"])
            selected.append(item)
            spent += size

    sections = [
        {
            "id": f"sec-{i:03d}",
            "title": item["path"],
            "position": item["path"],
            "chars": len(item["content"]),
            "content": item["content"],
        }
        for i, item in enumerate(selected, 1)
    ]

    return {
        "title": root.name.replace("_", " ").replace("-", " ").title(),
        "source_type": "repo",
        "source_ref": str(root),
        "slug": slugify(root.name),
        "total_files_scanned": len(candidates),
        "selected_files": len(selected),
        "sections": sections,
    }


def extract_skill_dir(path: Path) -> dict[str, Any]:
    root = path.parent if path.is_file() and path.name == "SKILL.md" else path
    files: list[Path] = [root / "SKILL.md"]
    refs = root / "references"
    if refs.is_dir():
        files.extend(sorted(p for p in refs.rglob("*") if p.is_file()))

    sections: list[dict[str, Any]] = []
    for fpath in files:
        if not fpath.exists():
            continue
        try:
            body = fpath.read_text(encoding="utf-8").strip()
        except UnicodeDecodeError:
            continue
        if not body:
            continue
        rel = fpath.relative_to(root).as_posix()
        idx = len(sections) + 1
        sections.append({
            "id": f"sec-{idx:03d}",
            "title": rel,
            "position": rel,
            "chars": len(body),
            "content": body,
        })

    return {
        "title": root.name.replace("_", " ").replace("-", " ").title(),
        "source_type": "skill",
        "source_ref": str(root),
        "slug": slugify(root.name),
        "sections": sections,
    }


def extract(source: str, *, max_chars: int = 200_000) -> dict[str, Any]:
    path = Path(source)
    if not path.exists():
        raise FileNotFoundError(f"Source path not found: {source}")

    if path.is_dir():
        if (path / "SKILL.md").exists():
            return extract_skill_dir(path)
        return extract_repo(path, max_chars_budget=max_chars)

    if path.name == "SKILL.md":
        return extract_skill_dir(path)

    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return extract_pdf(path)
    if suffix in {".srt", ".vtt"}:
        return extract_subtitles(path)
    return extract_text_file(path)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Extract structured sections from a local source into JSON."
    )
    parser.add_argument("source", help="Path to file, repository, or skill directory")
    parser.add_argument("-o", "--output", help="Write JSON output to file instead of stdout")
    parser.add_argument(
        "--max-chars",
        type=int,
        default=200_000,
        help="Character budget for repository scans (default: 200000)",
    )
    args = parser.parse_args()

    try:
        payload = extract(args.source, max_chars=args.max_chars)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    serialized = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(serialized, encoding="utf-8")
        print(
            f"Extracted {len(payload['sections'])} section(s) from {payload['source_type']} "
            f"-> {out_path}"
        )
    else:
        print(serialized)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
