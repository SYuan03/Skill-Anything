"""Tests for parser/exporter/CLI fixes, Agensi marketplace tooling, and the Agent Skill."""

from __future__ import annotations

import json
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

import skill_anything
from skill_anything.cli import app
from skill_anything.exporters.portable_exporter import WebExporter
from skill_anything.exporters.skill_exporter import SkillExporter
from skill_anything.generators._concurrent import language_instruction
from skill_anything.generators.knowledge_gen import KnowledgeGenerator
from skill_anything.grounding import split_sections_for_generation, split_sentences
from skill_anything.interactive.quiz_runner import QuizRunner
from skill_anything.linting import SkillLinter
from skill_anything.models import (
    Difficulty,
    Flashcard,
    GlossaryEntry,
    KnowledgeChunk,
    PracticeExercise,
    QuestionType,
    QuizQuestion,
    Section,
    SkillPack,
    SourceCitation,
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


# ----------------------------------------------------------------------
# Upgraded WebExporter, --lang multilingual + CJK, Agent Skill v1.1.0, Live Demo
# ----------------------------------------------------------------------


def test_upgraded_web_exporter_features_version_and_xss_safety(tmp_path: Path):
    cit = SourceCitation(
        section="Intro",
        locator="p. 1",
        excerpt="Self-attention connects all positions with O(1) sequential ops.",
    )
    pack = SkillPack(
        title="XSS </script> & Tables Pack",
        source_type=SourceType.TEXT,
        source_ref="notes.md",
        summary="Covers **self-attention** and `O(1)` scaling.",
        detailed_notes="### Code\n\n```python\nprint('hi')\n```\n\n> Quoted line\n",
        cheat_sheet="| Layer | Ops |\n|:---|:---|\n| Self-Attention | `O(1)` |\n",
        quiz_questions=[
            QuizQuestion(
                question="Which layer uses O(1) sequential ops?",
                options=["A) RNN", "B) Self-Attention", "C) LSTM", "D) GRU"],
                answer="B) Self-Attention",
                explanation="All pairs connect directly.",
                difficulty=Difficulty.EASY,
                question_type=QuestionType.MULTIPLE_CHOICE,
                citation=cit,
            )
        ],
        flashcards=[
            Flashcard(front="Seq ops?", back="O(1)", tags=["complexity"], citation=cit),
        ],
        practice_exercises=[
            PracticeExercise(
                title="Derive complexity",
                description="Compute attention ops.",
                solution="O(n^2 d)",
                citation=cit,
            )
        ],
    )
    out_html = WebExporter().export(pack, tmp_path)
    content = out_html.read_text(encoding="utf-8")

    assert f"Skill-Anything v{skill_anything.__version__}" in content
    assert "https://github.com/SYuan03/Skill-Anything" in content
    assert "optionMatchesAnswer" in content
    assert "q-missed-btn" in content
    assert 'data-rate="mastered"' in content
    assert "splitTableRow" in content
    assert "code-block" in content
    assert "Verified citations:" in content
    assert "inline((p.summary" in content
    assert "<script src=" not in content
    assert "<link rel=" not in content
    assert "\\u003c/script\\u003e" in content


def test_cjk_sentence_and_chunk_splitting_and_offline_generation(tmp_path: Path):
    cjk_text = (
        "分布式系统由多个通过网络通信的独立节点组成。"
        "由于网络可能发生延迟或分区，节点之间必须依赖共识算法达成一致！"
        "Raft 通过领导者选举和日志复制简化了共识流程？"
        "每个任期最多只会选出一个领导者来接收客户端写请求。"
    )
    sents = split_sentences(cjk_text)
    assert len(sents) == 4
    assert sents[0].endswith("。")
    assert sents[1].endswith("！")
    assert sents[2].endswith("？")

    long_cjk = cjk_text * 40
    sec = Section(
        id="sec-cjk",
        title="第一章 分布式共识",
        chunks=[KnowledgeChunk(content=long_cjk, section="第一章 分布式共识", chunk_index=0)],
    )
    windows = split_sections_for_generation([sec], max_chars=300)
    assert len(windows) > 1
    assert all(w.total_chars <= 300 for w in windows)
    assert all(w.content.rstrip()[-1] in "。！？" for w in windows[:-1])
    reconstructed = "".join(w.content for w in windows)
    assert "分布式系统由多个通过网络通信的独立节点组成。" in reconstructed
    assert "每个任期最多只会选出一个领导者来接收客户端写请求。" in reconstructed

    # Offline end-to-end generation on pure CJK text should not crash or drop sentences.
    src = tmp_path / "cjk.md"
    src.write_text(f"# 分布式共识\n\n{cjk_text}\n", encoding="utf-8")
    runner = CliRunner()
    out_dir = tmp_path / "out_cjk"
    res = runner.invoke(app, ["text", str(src), "-o", str(out_dir), "--lang", "zh"])
    assert res.exit_code == 0, res.output
    data = yaml.safe_load((out_dir / "cjk.yaml").read_text(encoding="utf-8"))
    assert data["metadata"]["language"] == "zh"
    assert data["summary"]
    assert data["quiz_questions"]


def test_language_instruction_and_cli_lang_cross_lingual_grounding(monkeypatch, tmp_path: Path):
    assert language_instruction("auto") == ""
    zh_inst = language_instruction("zh")
    assert "Simplified Chinese" in zh_inst
    assert "evidence" in zh_inst
    assert "True" in zh_inst and "False" in zh_inst

    quote = "Consistent hashing minimizes key remapping when cluster nodes join or leave."
    seen_prompts: list[str] = []

    def fake_chat(messages, **kwargs):
        prompt = messages[0]["content"]
        seen_prompts.append(prompt)
        if '"cheat_sheet"' in prompt:
            return json.dumps(
                {
                    "summary": "一致性哈希用于在节点扩缩容时最小化键重映射。",
                    "key_concepts": ["一致性哈希：减少扩缩容数据迁移"],
                    "cheat_sheet": "将节点与键映射到同一哈希环。",
                    "takeaways": ["使用虚拟节点均衡负载"],
                    "learning_path": {"prerequisites": [], "next_steps": [], "resources": []},
                }
            )
        if '"question"' in prompt:
            return json.dumps(
                [
                    {
                        "question": "一致性哈希在集群节点增删时是否能最小化键的重映射？",
                        "type": "true_false",
                        "answer": "True",
                        "explanation": "只有相邻区间的键需要迁移。",
                        "difficulty": "easy",
                        "evidence": quote,
                    }
                ]
            )
        if '"front"' in prompt:
            return json.dumps(
                [
                    {
                        "front": "一致性哈希的核心优势是什么？",
                        "back": "在节点加入或离开时最小化键重映射。",
                        "tags": ["hashing"],
                        "evidence": quote,
                    }
                ]
            )
        if '"hints"' in prompt:
            return json.dumps(
                [
                    {
                        "title": "设计虚拟节点哈希环",
                        "description": "为一个 4 节点缓存集群设计一致性哈希环。",
                        "type": "design",
                        "difficulty": "medium",
                        "hints": ["为每个物理节点分配多个虚拟节点"],
                        "solution": "使用有序环结构并顺时针查找最近节点。",
                        "evidence": quote,
                    }
                ]
            )
        return json.dumps(
            {
                "summary": "一致性哈希简介。",
                "key_concepts": ["一致性哈希：最小化键迁移"],
                "glossary": [{"term": "一致性哈希", "definition": "减少节点变动重映射的哈希策略"}],
                "notes": "### 一致性哈希\n- 最小化键重映射。",
                "evidence": [quote],
            }
        )

    monkeypatch.setattr("skill_anything.llm.is_available", lambda: True)
    monkeypatch.setattr("skill_anything.llm.chat", fake_chat)

    src = tmp_path / "hashing.md"
    src.write_text(f"# Consistent Hashing\n\n{quote}\n", encoding="utf-8")
    out_dir = tmp_path / "out_lang"

    runner = CliRunner()
    res = runner.invoke(app, ["text", str(src), "-o", str(out_dir), "--lang", "zh"])
    assert res.exit_code == 0, res.output
    assert any("Simplified Chinese" in p for p in seen_prompts)

    # Strict audit must pass: prose is Chinese while verbatim evidence stays English!
    audit_res = runner.invoke(app, ["audit", str(out_dir / "hashing.yaml"), "--strict"])
    assert audit_res.exit_code == 0, audit_res.output

    # Switching --lang en on the same output dir must NOT reuse the --lang zh cache entries.
    calls_before = len(seen_prompts)
    res_en = runner.invoke(app, ["text", str(src), "-o", str(out_dir), "--lang", "en"])
    assert res_en.exit_code == 0, res_en.output
    assert len(seen_prompts) > calls_before


def test_agent_skill_v11_render_outputs_and_strict_quote_validation(tmp_path: Path):
    quote = "Transformers rely entirely on self-attention to draw global dependencies."
    sections_path = tmp_path / "sections.json"
    sections_path.write_text(
        json.dumps(
            {
                "title": "Transformer Intro",
                "sections": [
                    {"id": "sec-001", "title": "Intro", "content": quote}
                ],
            }
        ),
        encoding="utf-8",
    )

    good_pack = {
        "title": "Transformer Intro",
        "source_type": "text",
        "source_ref": "intro.md",
        "summary": "Transformers use **self-attention** with `O(1)` sequential steps.",
        "detailed_notes": "### Architecture\n\n```python\nattn = softmax(q @ k.T)\n```\n",
        "key_concepts": ["Self-Attention: global dependency modeling"],
        "glossary": [{"term": "Self-Attention", "definition": "Global token interaction"}],
        "cheat_sheet": "| Layer | Ops |\n|:---|:---|\n| Self-Attention | `O(1)` |\n",
        "takeaways": ["Use self-attention for parallelism"],
        "quiz_questions": [
            {
                "question": "What do Transformers rely on for global dependencies?",
                "type": "multiple_choice",
                "difficulty": "easy",
                "options": [
                    "A) Self-attention",
                    "B) Recurrence",
                    "C) Pooling",
                    "D) Decision trees",
                ],
                "answer": "A) Self-attention",
                "explanation": "They replace recurrence with self-attention.",
                "source": {"section": "Intro", "locator": "p. 1", "excerpt": quote},
            }
        ],
        "flashcards": [
            {
                "front": "How do Transformers model global dependencies?",
                "back": "Entirely via self-attention.",
                "tags": ["attention"],
                "source": {"section": "Intro", "locator": "p. 1", "excerpt": quote},
            }
        ],
        "practice_exercises": [
            {
                "title": "Explain self-attention",
                "description": "Summarize why Transformers drop recurrence.",
                "difficulty": "easy",
                "hints": ["Think about parallelization"],
                "solution": "Self-attention connects all positions directly.",
                "source": {"section": "Intro", "locator": "p. 1", "excerpt": quote},
            }
        ],
        "learning_path": {"prerequisites": ["Linear algebra"], "next_steps": ["Multi-head attention"]},
    }
    good_json = tmp_path / "good.json"
    good_json.write_text(json.dumps(good_pack, ensure_ascii=False), encoding="utf-8")

    # 1. Strict verbatim quote validation succeeds on real quote
    val_ok = subprocess.run(
        [
            sys.executable,
            str(AGENT_SKILL_DIR / "scripts" / "validate_pack.py"),
            str(good_json),
            "--source-sections",
            str(sections_path),
            "--strict",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert val_ok.returncode == 0, val_ok.stdout + val_ok.stderr
    val_report = json.loads(val_ok.stdout)
    assert val_report["ok"] is True
    assert val_report["metrics"]["citation_coverage"] == 1.0

    # 2. Strict verbatim quote validation FAILS on fabricated quote
    bad_pack = json.loads(json.dumps(good_pack))
    bad_pack["quiz_questions"][0]["source"]["excerpt"] = "This quote never existed in the source document."
    bad_json = tmp_path / "bad.json"
    bad_json.write_text(json.dumps(bad_pack), encoding="utf-8")
    val_fail = subprocess.run(
        [
            sys.executable,
            str(AGENT_SKILL_DIR / "scripts" / "validate_pack.py"),
            str(bad_json),
            "--source-sections",
            str(sections_path),
            "--strict",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert val_fail.returncode == 1
    assert "not found verbatim" in (val_fail.stdout + val_fail.stderr)

    # 3. render_outputs.py --format all emits .md, -site/index.html, -anki.tsv, and lint-clean child SKILL.md
    render_out = tmp_path / "rendered"
    ren = subprocess.run(
        [
            sys.executable,
            str(AGENT_SKILL_DIR / "scripts" / "render_outputs.py"),
            str(good_json),
            "--output",
            str(render_out),
            "--format",
            "all",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ren.returncode == 0, ren.stdout + ren.stderr
    assert (render_out / "transformer-intro.md").exists()
    site_html = (render_out / "transformer-intro-site" / "index.html").read_text(encoding="utf-8")
    assert "Verified citations:" in site_html
    assert "optionMatchesAnswer" in site_html
    assert "https://github.com/SYuan03/Skill-Anything" in site_html
    assert (render_out / "transformer-intro-anki.tsv").exists()
    child_skill = render_out / "transformer-intro"
    assert (child_skill / "SKILL.md").exists()
    child_lint = SkillLinter().lint(str(child_skill))
    assert child_lint.ok, f"Child skill lint errors: {child_lint.errors}"

    # Agensi guideline: keep every bundled script compact (< 20 KB).
    for script_path in (AGENT_SKILL_DIR / "scripts").glob("*.py"):
        assert script_path.stat().st_size < 20_000, f"{script_path.name} exceeds 20 KB"


def test_live_demo_and_svg_assets_are_valid():
    live_demo = REPO_ROOT / "assets" / "live-demo" / "index.html"
    assert live_demo.exists()
    html_text = live_demo.read_text(encoding="utf-8")
    assert 'id="pack-data" type="application/json"' in html_text
    assert "<script src=" not in html_text
    assert "<link rel=" not in html_text
    assert "Attention Is All You Need" in html_text

    # Every SVG asset must parse as valid XML so browsers never silently fail to load them.
    for svg_path in sorted((REPO_ROOT / "assets").glob("*.svg")):
        ET.parse(svg_path)


# ----------------------------------------------------------------------
# DeepSeek API, reasoning models, JSON repair, typography grounding, Mermaid & sa doctor
# ----------------------------------------------------------------------


def test_deepseek_zero_config_provider_resolution_and_reasoning_detection(monkeypatch):
    from skill_anything import llm as llm_module
    from skill_anything.generators._concurrent import resolve_fast_model, resolve_smart_model

    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-deepseek-test")
    cfg = llm_module.resolve_config()
    assert cfg["available"] is True
    assert cfg["provider"] == "deepseek"
    assert cfg["key_source"] == "DEEPSEEK_API_KEY"
    assert cfg["api_base"] == "https://api.deepseek.com/v1"
    assert cfg["model"] == "deepseek-chat"
    assert cfg["image_available"] is False
    assert resolve_fast_model() == "deepseek-chat"
    assert resolve_smart_model() == "deepseek-chat"

    # Two-tier DeepSeek combo: deepseek-chat (map) + deepseek-reasoner (reduce)
    monkeypatch.setenv("SKILL_ANYTHING_MODEL_FAST", "deepseek-chat")
    monkeypatch.setenv("SKILL_ANYTHING_MODEL_SMART", "deepseek-reasoner")
    assert resolve_fast_model() == "deepseek-chat"
    assert resolve_smart_model() == "deepseek-reasoner"

    assert llm_module.is_reasoning_model("deepseek-reasoner") is True
    assert llm_module.is_reasoning_model("deepseek/deepseek-r1") is True
    assert llm_module.is_reasoning_model("qwq-32b") is True
    assert llm_module.is_reasoning_model("deepseek-chat") is False
    assert llm_module._allows_custom_temperature("deepseek-reasoner") is False
    assert llm_module._allows_custom_temperature("deepseek-chat") is True


def test_deepseek_json_mode_fallback_thinking_strip_and_usage_tracking(monkeypatch):
    from skill_anything import llm as llm_module

    calls: list[dict] = []

    class FakeHttpError(Exception):
        def __init__(self, status_code: int, message: str) -> None:
            super().__init__(message)
            self.status_code = status_code

    class FakeResponse:
        def __init__(self, payload: dict, status_code: int = 200) -> None:
            self._payload = payload
            self.status_code = status_code

        def raise_for_status(self) -> None:
            if self.status_code >= 400:
                raise FakeHttpError(self.status_code, "response_format json_object unsupported")

        def json(self) -> dict:
            return self._payload

    class FakeClient:
        def __init__(self, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def post(self, url: str, **kwargs):
            body = dict(kwargs["json"])
            calls.append(body)
            # First call on custom gateway rejects response_format -> triggers retry
            if body["model"] == "custom-no-json" and "response_format" in body:
                return FakeResponse({}, status_code=400)
            if body["model"] == "deepseek-reasoner":
                return FakeResponse(
                    {
                        "choices": [
                            {
                                "message": {
                                    "content": "<think>Let me analyze step by step.</think>\n{\"summary\": \"Clean result\"}"
                                }
                            }
                        ],
                        "usage": {
                            "prompt_tokens": 300,
                            "completion_tokens": 120,
                            "prompt_cache_hit_tokens": 200,
                        },
                    }
                )
            return FakeResponse(
                {
                    "choices": [{"message": {"content": '{"questions": []}'}}],
                    "usage": {
                        "prompt_tokens": 500,
                        "completion_tokens": 80,
                        "prompt_cache_hit_tokens": 400,
                    },
                }
            )

    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-ds-test")
    monkeypatch.setattr("skill_anything.llm._get_client", lambda: (None, "deepseek-chat"))
    monkeypatch.setattr("httpx.Client", FakeClient)

    # 1. deepseek-chat uses response_format=json_object & tracks DeepSeek cache hits
    r1 = llm_module.chat([{"role": "user", "content": "Return JSON"}], model="deepseek-chat", json_mode=True)
    assert r1 == '{"questions": []}'
    assert calls[-1]["response_format"] == {"type": "json_object"}
    assert "temperature" in calls[-1]

    # 2. deepseek-reasoner omits temperature & response_format, expands max_tokens, strips <think>
    r2 = llm_module.chat(
        [{"role": "user", "content": "Return JSON"}],
        model="deepseek-reasoner",
        max_tokens=2048,
        json_mode=True,
    )
    assert r2 == '{"summary": "Clean result"}'
    assert "temperature" not in calls[-1]
    assert "response_format" not in calls[-1]
    assert calls[-1]["max_tokens"] >= 8192

    # 3. Unsupported gateway auto-falls back from json_object on HTTP 400 and caches capability
    r3 = llm_module.chat([{"role": "user", "content": "Return JSON"}], model="custom-no-json", json_mode=True)
    assert r3 == '{"questions": []}'
    assert "response_format" in calls[-2]
    assert "response_format" not in calls[-1]

    usage = llm_module.get_usage()
    assert usage["calls"] == 3
    assert usage["prompt_tokens"] == 1300
    assert usage["cached_tokens"] == 1000


def test_resilient_json_utils_and_typography_grounding_and_quiz_normalization():
    from skill_anything.generators._json_utils import parse_llm_json_list, parse_llm_json_object
    from skill_anything.generators.quiz_gen import QuizGenerator
    from skill_anything.grounding import citation_from_evidence

    # LaTeX backslashes + <think> + trailing comma + JSON-object wrapper
    raw_obj = """<think>Checking formula...</think>
```json
{
  "summary": "Scaled by \\sqrt{d_k} and \\frac{1}{2}",
  "notes": "Formula: \\alpha + \\beta",
}
```"""
    parsed_obj = parse_llm_json_object(raw_obj)
    assert parsed_obj is not None
    assert "sqrt" in parsed_obj["summary"]

    raw_wrapped_quiz = """```json
{
  "questions": [
    {
      "question": "What scales dot-product attention?",
      "type": "multiple_choice",
      "options": ["A. d_k", "B. \\sqrt{d_k}", "C. d_model", "D. N"],
      "answer": "Option B",
      "explanation": "Prevents softmax saturation.",
      "difficulty": "easy",
      "evidence": "scale by sqrt(d_k)"
    },
  ]
}
```"""
    items = parse_llm_json_list(raw_wrapped_quiz, wrapper_keys=("questions",), required_key="question")
    assert items is not None and len(items) == 1
    q = QuizGenerator._item_to_question(items[0])
    assert q is not None
    assert q.answer.startswith("B.")
    assert QuizGenerator._is_well_formed(q) is True

    # Malformed answer not matching any option is rejected
    bad_q = QuizGenerator._item_to_question(
        {
            "question": "Pick one?",
            "type": "multiple_choice",
            "options": ["A. One", "B. Two", "C. Three", "D. Four"],
            "answer": "Something unrelated",
            "explanation": "Reason.",
            "difficulty": "easy",
        }
    )
    assert bad_q is not None and QuizGenerator._is_well_formed(bad_q) is False

    # Unparseable garbage returns None (not []) so map_llm retries instead of caching []
    assert parse_llm_json_list("Sorry, I cannot comply.", wrapper_keys=("questions",)) is None

    # Typography-aware exact grounding matches PDF curly quotes/em-dash & Markdown bold
    sec = Section(
        id="sec-typo",
        title="PDF Section",
        chunks=[
            KnowledgeChunk(
                content="The **Transformer**—using “self-attention”—achieves `O(1)` sequential ops.",
                section="PDF Section",
                chunk_index=0,
            )
        ],
    )
    cit = citation_from_evidence(sec, '"The Transformer-using "self-attention"-achieves O(1) sequential ops..."')
    assert cit is not None
    assert citation_from_evidence(sec, "Completely fabricated sentence not in source") is None


def test_mermaid_fallback_and_sa_doctor_for_deepseek(monkeypatch, sample_pack: SkillPack, tmp_path: Path):
    from skill_anything.engine import Engine

    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-deepseek-doctor")
    monkeypatch.setenv("SKILL_ANYTHING_MODEL_FAST", "deepseek-chat")
    monkeypatch.setenv("SKILL_ANYTHING_MODEL_SMART", "deepseek-reasoner")

    # Study guide automatically gets a Mermaid Concept Map when using text-only DeepSeek API
    Engine().write(sample_pack, tmp_path, format="study")
    md_text = (tmp_path / "machine-learning-basics.md").read_text(encoding="utf-8")
    assert "## Concept Map" in md_text
    assert "```mermaid" in md_text
    assert "flowchart TD" in md_text

    # sa doctor --json reports DeepSeek provider, models, reasoning & mermaid fallback cleanly
    runner = CliRunner()
    res = runner.invoke(app, ["doctor", "--json"])
    assert res.exit_code == 0, res.output
    diag = json.loads(res.output)
    assert diag["provider"] == "deepseek"
    assert diag["fast_model"] == "deepseek-chat"
    assert diag["fast_is_reasoning"] is False
    assert diag["smart_model"] == "deepseek-reasoner"
    assert diag["smart_is_reasoning"] is True
    assert diag["concept_map_mode"] == "mermaid-auto"


def test_llm_transient_retry_hybrid_thinking_and_no_proxy(monkeypatch):
    from types import SimpleNamespace

    from skill_anything import llm

    monkeypatch.setenv("SKILL_ANYTHING_API_KEY", "sk-custom-vllm")
    monkeypatch.setenv("SKILL_ANYTHING_API_BASE", "https://vllm.example.jdcloud.com/v1")
    monkeypatch.setenv("SKILL_ANYTHING_MODEL", "deepseek-v4.1-flash-1214")
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:7897")
    monkeypatch.setenv("NO_PROXY", "localhost,.jdcloud.com")
    monkeypatch.setenv("SKILL_ANYTHING_DISABLE_THINKING", "1")
    monkeypatch.setenv("SKILL_ANYTHING_MAX_RETRIES", "4")
    monkeypatch.setattr("skill_anything.llm.time.sleep", lambda _: None)

    cfg = llm.resolve_config()
    assert cfg["proxy"] == ""
    assert cfg["disable_thinking"] is True

    calls: list[dict] = []

    class FakeTransientError(Exception):
        status_code = 503

    class FakeCompletions:
        def create(self, **kwargs):
            calls.append(dict(kwargs))
            # 1st call: Envoy 503 overflow -> retried
            if len(calls) == 1:
                raise FakeTransientError("upstream connect error: overflow")
            # 2nd call: hybrid thinking consumes max_tokens -> triggers auto-expand
            if len(calls) == 2:
                return SimpleNamespace(
                    choices=[
                        SimpleNamespace(
                            finish_reason="length",
                            message=SimpleNamespace(content="", reasoning="Thinking deeply..."),
                        )
                    ],
                    usage={
                        "prompt_tokens": 50,
                        "completion_tokens": 128,
                        "completion_tokens_details": {"reasoning_tokens": 128},
                    },
                )
            # 3rd call: expanded max_tokens succeeds cleanly
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        finish_reason="stop",
                        message=SimpleNamespace(content='{"ok": true}', reasoning="Done"),
                    )
                ],
                usage={
                    "prompt_tokens": 50,
                    "completion_tokens": 30,
                    "completion_tokens_details": {"reasoning_tokens": 20},
                },
            )

    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    monkeypatch.setattr(llm, "_get_client", lambda: (fake_client, "deepseek-v4.1-flash-1214"))

    out = llm.chat([{"role": "user", "content": "Return JSON"}], max_tokens=128, json_mode=True)
    assert out == '{"ok": true}'
    assert len(calls) == 3
    assert calls[0]["extra_body"] == {"chat_template_kwargs": {"enable_thinking": False}}
    assert calls[2]["max_tokens"] >= 8192
    usage = llm.get_usage()
    assert usage["reasoning_tokens"] == 148


def test_pdf_parser_tracks_true_pages_and_splits_unbookmarked_references():
    from skill_anything.engine import Engine
    from skill_anything.parsers.pdf_parser import PDFParser

    parser = PDFParser()
    pages = [
        (1, "Abstract and introduction to the neural model architecture. " * 20),
        (2, "Method details on page two with mathematical formulation. " * 45),
        (3, "Training setup on page three with optimizer schedules. " * 45),
        (4, "Conclusion summary of experimental findings.\n\nReferences\n[1] Doe et al., 2024."),
        (5, "[2] Smith et al., 2025. Another cited paper.\n[3] Lee et al., 2026."),
    ]
    ranges = [("Intro", 1, 1), ("Method", 2, 3), ("Conclusion", 4, 5)]
    sections = parser._build_sections(pages, ranges, "paper.pdf")

    titles = [s.title for s in sections]
    assert titles == ["Intro", "Method", "Conclusion", "References"]

    # Method section spans pages 2 and 3; chunks must carry both true page numbers.
    method_pages = {c.source_page for c in sections[1].chunks}
    assert method_pages == {2, 3}

    # References section is cleanly split and flagged as backmatter.
    assert sections[2].metadata.get("is_backmatter") is None
    assert "References" not in sections[2].content
    assert sections[3].metadata.get("is_backmatter") is True

    # Engine._build skips backmatter sections from generation while recording metadata.
    pack = Engine()._build(sections, SourceType.PDF, "paper.pdf", "Test Paper")
    assert pack.metadata.get("skipped_backmatter") == ["References"]
    assert all("Smith et al." not in q.question for q in pack.quiz_questions)


def test_llm_timeline_option_balancing_near_dedupe_and_offline_svg_concept_map(
    monkeypatch, sample_pack: SkillPack, tmp_path: Path,
):
    from skill_anything.exporters.portable_exporter import WebExporter
    from skill_anything.generators.knowledge_gen import KnowledgeGenerator
    from skill_anything.generators.quiz_gen import QuizGenerator
    from skill_anything.grounding import dedupe_by_text
    from skill_anything.models import Difficulty, QuestionType, QuizQuestion

    # 1. KnowledgeGenerator uses LLM per-section summaries for timeline instead of raw PDF first lines
    sec = Section(
        id="sec-001",
        title="Architecture",
        chunks=[
            KnowledgeChunk(
                content="(a) Figure caption noise.\nThe backbone uses sparse and linear attention for long contexts.",
                section="Architecture",
                section_id="sec-001",
                chunk_index=0,
                source_page=2,
            )
        ],
        metadata={"page_start": 2, "page_end": 2},
    )
    monkeypatch.setattr("skill_anything.llm.is_available", lambda: True)
    monkeypatch.setattr(
        "skill_anything.llm.chat",
        lambda messages, **kw: json.dumps(
            {
                "summary": "本节详解稀疏与线性混合注意力骨干架构。",
                "key_concepts": ["混合注意力：支持长上下文处理。"],
                "glossary": [],
                "notes": "### 架构\n- 稀疏与线性注意力混合。",
                "evidence": ["The backbone uses sparse and linear attention for long contexts."],
                "cheat_sheet": "### Quick Ref",
                "takeaways": ["Review hybrid attention."],
                "learning_path": {"prerequisites": [], "next_steps": [], "resources": []},
            },
            ensure_ascii=False,
        ),
    )
    k_out = KnowledgeGenerator(cache_dir=tmp_path / "kcache", concurrency=1, language="zh").generate([sec])
    assert len(k_out.timeline) == 1
    assert k_out.timeline[0].position == "p.2"
    assert "混合注意力" in k_out.timeline[0].summary
    assert "Figure caption" not in k_out.timeline[0].summary

    # 2. QuizGenerator._balance_option_positions breaks Option-A bias while protecting letter-referencing explanations
    qs = [
        QuizQuestion(
            question=f"Unique conceptual question number {i} about scientific encoders?",
            options=["A. Correct idea", "B. Wrong 1", "C. Wrong 2", "D. Wrong 3"],
            answer="A. Correct idea",
            explanation="Scientific encoders map domain inputs into local states.",
            difficulty=Difficulty.MEDIUM,
            question_type=QuestionType.MULTIPLE_CHOICE,
        )
        for i in range(12)
    ]
    protected = QuizQuestion(
        question="Letter-sensitive explanation question?",
        options=["A. Correct idea", "B. Wrong 1", "C. Wrong 2", "D. Wrong 3"],
        answer="A. Correct idea",
        explanation="Option B is wrong because it omits the projector.",
        difficulty=Difficulty.MEDIUM,
        question_type=QuestionType.MULTIPLE_CHOICE,
    )
    QuizGenerator._balance_option_positions([*qs, protected])
    letters = {q.answer[0] for q in qs}
    assert len(letters) >= 3
    for q in qs:
        assert q.answer in q.options
        assert "Correct idea" in q.answer
    assert protected.answer == "A. Correct idea"

    # 3. Near-duplicate deduplication removes overlapping CJK exercise titles while keeping distinct ones
    titles = [
        "为多模态科学输入设计统一编码与投影接口",
        "为多模态科学输入设计统一编码与投影器接口",
        "从执行轨迹构建带权工具组合图",
    ]
    deduped = dedupe_by_text(titles, lambda x: x, similarity_threshold=0.60)
    assert len(deduped) == 2
    assert "从执行轨迹构建带权工具组合图" in deduped

    # 4. WebExporter embeds an offline clickable SVG concept map & CJK font stack
    index_path = WebExporter().export(sample_pack, tmp_path / "web")
    html_text = index_path.read_text(encoding="utf-8")
    assert "conceptMapSvg" in html_text
    assert "data-jump-concept" in html_text
    assert "PingFang SC" in html_text
