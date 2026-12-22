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
