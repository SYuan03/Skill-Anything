"""Tests for parser/exporter/CLI fixes, Agensi marketplace tooling, and the Agent Skill."""

from __future__ import annotations

import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from skill_anything.cli import app
from skill_anything.exporters.skill_exporter import SkillExporter
from skill_anything.generators.knowledge_gen import KnowledgeGenerator
from skill_anything.interactive.quiz_runner import QuizRunner
from skill_anything.linting import SkillLinter
from skill_anything.models import (
    Difficulty,
    GlossaryEntry,
    KnowledgeChunk,
    QuestionType,
    QuizQuestion,
    Section,
    SkillPack,
    SourceType,
    slugify,
)
from skill_anything.parsers.video_parser import VideoParser
from skill_anything.parsers.web_parser import WebParser

REPO_ROOT = Path(__file__).resolve().parent.parent
AGENT_SKILL_DIR = REPO_ROOT / "skills" / "skill-anything"


# ----------------------------------------------------------------------
# Knowledge generator offline timeline & reduce fallback
# ----------------------------------------------------------------------


def test_knowledge_gen_offline_populates_timeline_and_reduce_fallback(monkeypatch, tmp_path: Path):
    source_sentence = "Distributed consensus lets nodes agree on a single value reliably."
    sections = [
        Section(
            id="sec-001",
            title="Chapter 1",
            chunks=[
                KnowledgeChunk(
                    content=source_sentence,
                    section="Chapter 1",
                    chunk_index=0,
                )
            ],
        )
    ]

    offline = KnowledgeGenerator().generate(sections)
    assert len(offline.timeline) == 1
    assert offline.timeline[0].title == "Chapter 1"

    def fake_chat(messages, **kwargs):
        if '"cheat_sheet"' in messages[0]["content"]:
            raise RuntimeError("transient 503 during reduce")
        return json.dumps(
            {
                "summary": "Map summary kept.",
                "key_concepts": ["Consensus: agreement"],
                "glossary": [{"term": "Consensus", "definition": "Agreement among nodes"}],
                "notes": "Map notes kept.",
                "evidence": [source_sentence],
            }
        )

    monkeypatch.setattr("skill_anything.llm.is_available", lambda: True)
    monkeypatch.setattr("skill_anything.llm.chat", fake_chat)

    fallback = KnowledgeGenerator(cache_dir=tmp_path / "cache", concurrency=1).generate(sections)
    assert "Map summary kept." in fallback.summary
    assert "Map notes kept." in fallback.detailed_notes
    assert len(fallback.glossary) == 1


# ----------------------------------------------------------------------
# Parsers, models, and interactive quiz fixes
# ----------------------------------------------------------------------


def test_slugify_never_leaves_trailing_hyphen():
    long_title = "a" * 59 + " " + "extra-words-that-get-truncated"
    slug = slugify(long_title)
    assert len(slug) <= 60
    assert not slug.endswith("-")
    assert not slug.startswith("-")


def test_web_parser_preserves_short_headings():
    html = """
    <html><head><title>Short Headings Test</title></head><body><article>
      <h2>Setup</h2>
      <p>Install the package using pip and verify your environment is ready.</p>
      <h2>API</h2>
      <p>Import Engine from skill_anything and call from_web on any URL.</p>
    </article></body></html>
    """
    parser = WebParser()
    # Regex fallback works even without optional beautifulsoup4 installed.
    title, text = parser._extract_regex(html)
    sections = parser._build_sections(text, title, "https://example.com/docs")
    titles = [s.title for s in sections]
    assert "Setup" in titles
    assert "API" in titles


def test_web_parser_bs4_preserves_short_headings():
    pytest.importorskip("bs4")
    html = """
    <html><head><title>Short Headings Test</title></head><body><article>
      <h2>Setup</h2>
      <p>Install the package using pip and verify your environment is ready.</p>
      <h2>API</h2>
      <p>Import Engine from skill_anything and call from_web on any URL.</p>
    </article></body></html>
    """
    parser = WebParser()
    title, text = parser._extract_bs4(html)
    sections = parser._build_sections(text, title, "https://example.com/docs")
    titles = [s.title for s in sections]
    assert "Setup" in titles
    assert "API" in titles


def test_video_parser_srt_and_vtt_preserve_full_timestamps_for_bucketing():
    srt = (
        "1\n00:00:10,000 --> 00:00:20,000\nOpening remarks about systems.\n\n"
        "2\n00:06:30,000 --> 00:06:45,000\nSecond five minute bucket topic.\n"
    )
    segs = VideoParser._parse_srt_text(srt)
    assert segs[0][0] == "00:00:10"
    assert segs[1][0] == "00:06:30"
    sections = VideoParser()._build_sections(segs, "talk.srt")
    assert len(sections) == 2

    vtt = (
        "WEBVTT\n\n"
        "00:01:00.000 --> 00:01:10.000\nIntro segment.\n\n"
        "01:02:00.000 --> 01:02:15.000\nOne hour mark segment.\n"
    )
    vtt_segs = VideoParser._parse_vtt_text(vtt)
    assert vtt_segs[1][0] == "01:02:00"
    assert VideoParser._timestamp_to_seconds(vtt_segs[1][0]) == 3720


def test_quiz_runner_accepts_paren_options():
    q = QuizQuestion(
        question="Pick A",
        options=["A) Alpha", "B) Beta", "C) Gamma", "D) Delta"],
        answer="A) Alpha",
        difficulty=Difficulty.EASY,
        question_type=QuestionType.MULTIPLE_CHOICE,
    )
    assert QuizRunner._check_answer("a", q) is True
    assert QuizRunner._check_answer("B", q) is False


# ----------------------------------------------------------------------
# Exporter, linter, and CLI sa package
# ----------------------------------------------------------------------


def test_exporter_description_cap_portable_quiz_and_table_escaping(tmp_path: Path):
    pack = SkillPack(
        title="Pipe | Test",
        source_type=SourceType.TEXT,
        source_ref="pipe.md",
        summary="Summary text.",
        key_concepts=[f"Concept {'x' * 250}: detail" for _ in range(5)],
        glossary=[GlossaryEntry(term="A|B", definition="Either A | B\nnext line")],
    )
    skill_dir = SkillExporter().export(pack, tmp_path)
    md = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
    assert "${CLAUDE_SKILL_DIR}" not in md
    assert "python scripts/quiz.py" in md

    fm_raw = md.split("---\n", 2)[1]
    fm = yaml.safe_load(fm_raw)
    assert len(fm["description"]) <= 1024

    glossary_md = (skill_dir / "references" / "glossary.md").read_text(encoding="utf-8")
    assert r"A\|B" in glossary_md
    assert r"A \| B next line" in glossary_md

    # Exported scripts/quiz.py must compile and exit 0 cleanly even when quiz.yaml is absent.
    proc = subprocess.run(
        [sys.executable, str(skill_dir / "scripts" / "quiz.py")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "No quiz file found" in proc.stdout or "No questions" in proc.stdout


def test_skill_linter_validates_agent_skills_spec_and_secrets(tmp_path: Path):
    bad_dir = tmp_path / "Bad_Name"
    bad_dir.mkdir()
    (bad_dir / "SKILL.md").write_text(
        "---\nname: Bad_Name\ndescription: "
        + ("x" * 1100)
        + "\n---\n# Bad\nSee [doc](references/missing.md)\n",
        encoding="utf-8",
    )
    (bad_dir / ".env").write_text("SECRET=1\n", encoding="utf-8")
    (bad_dir / "notes.md").write_text("key = sk-abcdefghijklmnopqrstuvwxyz123456\n", encoding="utf-8")

    result = SkillLinter().lint(str(bad_dir))
    assert not result.ok
    messages = "\n".join(i.message.lower() for i in result.errors)
    assert "lowercase" in messages
    assert "1024" in messages
    assert "missing.md" in messages
    assert ".env" in messages
    assert "secret" in messages


def test_package_zip_strips_clutter_and_cli_package_works(sample_pack: SkillPack, tmp_path: Path):
    skill_dir = SkillExporter().export(sample_pack, tmp_path)
    (skill_dir / ".DS_Store").write_bytes(b"junk")
    (skill_dir / "scripts" / "__pycache__").mkdir()
    (skill_dir / "scripts" / "__pycache__" / "quiz.cpython-313.pyc").write_bytes(b"pyc")

    runner = CliRunner()
    zip_out = tmp_path / "packaged.zip"
    res = runner.invoke(app, ["package", str(skill_dir), "-o", str(zip_out)])
    assert res.exit_code == 0, res.output
    assert zip_out.exists()

    with zipfile.ZipFile(zip_out) as zf:
        names = zf.namelist()
    assert f"{skill_dir.name}/SKILL.md" in names
    assert not any(".DS_Store" in n or "__pycache__" in n or n.endswith(".pyc") for n in names)


def test_cli_text_with_mocked_llm_has_no_nested_live_error(monkeypatch, tmp_path: Path):
    """Regression test: CLI commands must not crash with Rich LiveError when LLM runs map_llm."""
    quote = "Binary search halves the sorted search space on every comparison."

    def fake_chat(messages, **kwargs):
        prompt = messages[0]["content"]
        if '"cheat_sheet"' in prompt:
            return json.dumps(
                {
                    "summary": "Global summary of binary search.",
                    "key_concepts": ["Binary search: logarithmic lookup"],
                    "cheat_sheet": "Divide sorted range in half.",
                    "takeaways": ["Sort inputs before binary search"],
                    "learning_path": {"prerequisites": [], "next_steps": [], "resources": []},
                }
            )
        if '"question"' in prompt:
            return json.dumps(
                [
                    {
                        "question": "Does binary search halve the sorted search space?",
                        "type": "true_false",
                        "answer": "True",
                        "explanation": "Each comparison eliminates half of the remaining range.",
                        "difficulty": "easy",
                        "evidence": quote,
                    }
                ]
            )
        if '"front"' in prompt:
            return json.dumps(
                [{"front": "How does binary search narrow its range?", "back": quote, "tags": ["search"], "evidence": quote}]
            )
        if '"hints"' in prompt:
            return json.dumps(
                [
                    {
                        "title": "Trace binary search",
                        "description": "Trace midpoint updates on a sorted list.",
                        "type": "analysis",
                        "difficulty": "easy",
                        "hints": ["Compare target with midpoint"],
                        "solution": "Halve low/high bounds each step.",
                        "evidence": quote,
                    }
                ]
            )
        return json.dumps(
            {
                "summary": "Binary search overview.",
                "key_concepts": ["Binary search: O(log n) lookup"],
                "glossary": [],
                "notes": "### Binary Search\n- Halves search range.",
                "evidence": [quote],
            }
        )

    monkeypatch.setattr("skill_anything.llm.is_available", lambda: True)
    monkeypatch.setattr("skill_anything.llm.chat", fake_chat)

    src = tmp_path / "lesson.md"
    src.write_text(f"# Algorithms\n\n{quote}\n", encoding="utf-8")
    out_dir = tmp_path / "out"

    runner = CliRunner()
    res = runner.invoke(app, ["text", str(src), "-o", str(out_dir), "-f", "all"])
    assert res.exit_code == 0, res.output
    assert (out_dir / "lesson.yaml").exists()
    assert (out_dir / "lesson" / "SKILL.md").exists()
    assert (out_dir / ".skill-anything").exists()


# ----------------------------------------------------------------------
# End-to-end validation of the packaged Skill-Anything Agent Skill
# ----------------------------------------------------------------------


def test_packaged_agent_skill_passes_linter_and_validator():
    assert AGENT_SKILL_DIR.exists()
    result = SkillLinter().lint(str(AGENT_SKILL_DIR))
    assert result.ok, f"Lint errors: {result.errors}"
    assert not result.warnings, f"Unexpected warnings: {result.warnings}"

    proc = subprocess.run(
        [
            sys.executable,
            str(AGENT_SKILL_DIR / "scripts" / "validate_pack.py"),
            str(AGENT_SKILL_DIR),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_agent_skill_scripts_end_to_end(sample_pack: SkillPack, tmp_path: Path):
    md_file = tmp_path / "notes.md"
    md_file.write_text("# Part 1\n\nAlpha content.\n\n# Part 2\n\nBeta content.\n", encoding="utf-8")
    sec_json = tmp_path / "sections.json"
    p1 = subprocess.run(
        [
            sys.executable,
            str(AGENT_SKILL_DIR / "scripts" / "extract_source.py"),
            str(md_file),
            "-o",
            str(sec_json),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert p1.returncode == 0, p1.stderr
    extracted = json.loads(sec_json.read_text(encoding="utf-8"))
    assert len(extracted["sections"]) == 2

    pack_json = tmp_path / "pack.json"
    pack_json.write_text(json.dumps(sample_pack.to_dict()), encoding="utf-8")
    script = str(AGENT_SKILL_DIR / "scripts" / "study_session.py")

    p_stats = subprocess.run(
        [sys.executable, script, "stats", str(pack_json), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert p_stats.returncode == 0, p_stats.stderr
    assert json.loads(p_stats.stdout)["due_flashcards"] == 2

    p_card = subprocess.run(
        [sys.executable, script, "next-card", str(pack_json), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert p_card.returncode == 0, p_card.stderr
    card_data = json.loads(p_card.stdout)
    assert card_data["due"] is True
    assert card_data["card_index"] == 0

    p_rec = subprocess.run(
        [sys.executable, script, "record-review", str(pack_json), "--card-index", "0", "--rating", "good"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert p_rec.returncode == 0, p_rec.stderr
    rec_data = json.loads(p_rec.stdout)
    assert rec_data["schedule"]["repetitions"] == 1
    assert rec_data["schedule"]["interval"] == 1

    p_grade = subprocess.run(
        [sys.executable, script, "grade", str(pack_json), "--question-index", "0", "--answer", "A"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert p_grade.returncode == 0, p_grade.stderr
    assert json.loads(p_grade.stdout)["correct"] is True

    p_val = subprocess.run(
        [sys.executable, str(AGENT_SKILL_DIR / "scripts" / "validate_pack.py"), str(pack_json)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert p_val.returncode == 0, p_val.stdout + p_val.stderr
