---
name: skill-anything
description: >-
  Turn any source—PDFs, YouTube or local videos, webpages, audio lectures,
  Markdown notes, code repositories, or even a bare topic—into a structured
  12-section study pack with notes, glossary, cheat sheet, 6-type quizzes,
  SM-2 spaced-repetition flashcards, hands-on exercises, visual concept maps,
  optional audio study briefings, and exportable SKILL.md packages. Use when
  the user wants to learn or study a document, repo, lecture, article, or
  topic, generate quizzes or flashcards, run spaced-repetition review, or
  package source material as an AI agent skill.
license: MIT
version: "1.0.0"
metadata:
  author: SYuan03
  repository: https://github.com/SYuan03/Skill-Anything
  version: "1.0.0"
---

# Skill-Anything

Convert any source material—or even a single topic prompt—into a complete, active-recall study pack and optional reusable `SKILL.md` artifact, directly inside your agent with zero personal API keys required.

## Capabilities & Modes

1. **Ingest Any Source**:
   - **Local files**: PDFs, Markdown/text, `.srt`/`.vtt` transcripts, local audio, code repositories, or existing `SKILL.md` directories.
   - **URLs & Topics**: Web articles, YouTube videos, public GitHub repos, or bare topics (researched live with citations when research tools are available).
2. **Generate a 12-Section Study Pack**:
   - Summary, Visual Concept Map (Flux image or Mermaid diagram), Outline/Timeline, Detailed Section Notes, Key Concepts, Glossary, One-Page Cheat Sheet, Actionable Takeaways, 6-Type Quiz (20–40 questions), Spaced-Repetition Flashcards (25–50 cards), Hands-On Exercises, and Learning Path.
3. **Interactive Active Recall in Chat**:
   - Run graded quizzes (6 cognitive levels, A–F grading) and persistent **SM-2 spaced-repetition** flashcard sessions using `scripts/study_session.py`.
4. **Optional Multimodal Upgrades (Agensi Hosted Tools)**:
   - **Perplexity & Exa**: Live web research, deep citations, and page extraction for topic-only packs or learning-path enrichment.
   - **Flux**: High-resolution visual concept map diagrams.
   - **ElevenLabs**: Lecture audio transcription (Scribe) and narrated audio study briefings / spoken flashcard reviews.
5. **Export as a Reusable Child Skill**:
   - Optionally package the generated study pack as a standalone `SKILL.md` directory (`references/`, `assets/`, `scripts/`) ready for Claude Code, Codex, Cursor, or Agensi.

## Workflow

Follow these steps in order whenever the user invokes this skill.

### Step 1: Identify Input & Desired Outputs

Determine:
- **Source**: File path, folder/repo path, URL, pasted text, or a bare topic to research.
- **Output mode** (default: `study`):
  - `study`: `<slug>.md` (12-section study guide) + `<slug>.json` or `<slug>.yaml` (structured data for quizzes/review) + optional concept map & audio briefing.
  - `skill`: Standalone exported `<slug>/` directory (`SKILL.md`, `references/`, `assets/`, `scripts/`).
  - `all`: Both study pack and exported child skill.
- **Optional Agensi tools**: If the user wants live topic research, a Flux concept map image, audio transcription, or an ElevenLabs spoken study briefing, check tool availability first (see `references/agensi-tools.md`). Always state estimated per-call tool usage and get user approval before invoking paid tools.

### Step 2: Extract Structured Sections

Do **not** truncate long sources into a single summary pass. Break the source into coherent sections first:

- **Local files, subtitles, repos, or existing skills**: Run the bundled extractor script to get clean JSON sections:
  ```bash
  python scripts/extract_source.py "<source-path>" --output "<work-dir>/sections.json"
  ```
- **Web URLs or bare topics**:
  - If connected to Agensi MCP, consult `references/agensi-tools.md` and use `find_tools` to locate **Exa** (for web extraction/search) and **Perplexity** (for cited synthesis).
  - Otherwise, use your built-in web reader/search or ask the user to paste/provide the text.
- **Audio files** (`.mp3`, `.wav`, `.m4a`, `.flac`, `.ogg`):
  - If connected to Agensi MCP, use `find_tools` for **ElevenLabs** speech-to-text (Scribe) to transcribe with timestamps.
  - Otherwise, if the `skill-anything` CLI (`sa`) or local Whisper is installed, use it; or ask the user for a transcript/subtitle file.

### Step 3: Map-Reduce Synthesis (Section-Aware, Zero Truncation)

Read `references/study-pack-schema.md` before generating content.

1. **Map (per section)**: For each extracted section, produce:
   - Concise section summary (120–200 words)
   - Self-contained structured notes (`###` subheadings, bullets, formulas, examples)
   - 2–5 key concepts and 2–6 domain glossary terms
   - Proportional quota of quiz questions, flashcards, and exercises so **every section is covered** (never stop after chapter 1–2).
2. **Reduce (whole document)**: Combine all section summaries, deduplicate the glossary, and synthesize:
   - Global 300–500 word executive summary
   - Top 10–15 ranked key concepts (foundational to advanced)
   - Dense one-page Markdown cheat sheet
   - 5–10 verb-first actionable takeaways
   - Learning path (prerequisites, next steps, recommended resources—enriched with citations if Perplexity/Exa is available)
   - Assemble `detailed_notes` deterministically in reading order from every section's notes.

### Step 4: Visual Concept Map & Optional Audio Briefing

- **Concept Map**:
  - If the user approves using **Flux** via Agensi (`references/agensi-tools.md`), generate a clean minimal white-background concept map image saved to `<output-dir>/<slug>-concept-map.png` (and `<output-dir>/<slug>/assets/concept-map.png` when exporting a skill).
  - Otherwise (or in addition), embed a clean `mermaid` `flowchart TD` concept map directly in the `## Concept Map` section of the Markdown study guide so there is always a visual diagram.
- **Spoken Study Briefing (Optional)**:
  - If the user asks for an audio summary, commute briefing, or spoken flashcard drill and approves **ElevenLabs** via Agensi (`references/agensi-tools.md`), script a tight 2–4 minute narration from the executive summary + key takeaways and render it via ElevenLabs TTS.

### Step 5: Write & Validate Deliverables

Read `references/output-templates.md` for exact file layouts and Markdown formatting.

1. Write the structured pack data (`<output-dir>/<slug>.yaml` or `<slug>.json`) and the 12-section Markdown study guide (`<output-dir>/<slug>.md`).
2. If `format` is `skill` or `all`, write the child skill directory (`<output-dir>/<slug>/SKILL.md`, `references/`, `assets/`, `scripts/`).
3. Validate the output before finishing:
   ```bash
   python scripts/validate_pack.py "<output-dir>/<slug>.yaml"
   ```
   (Pass the child skill directory path when validating an exported `SKILL.md` package.)

### Step 6: Run Active Recall (Quiz & Spaced-Repetition Review)

When the user asks to be quizzed or to review flashcards from any generated pack:

- **Interactive CLI or chat-driven spaced repetition**:
  ```bash
  # Check review queue / stats
  python scripts/study_session.py stats "<pack-file>"

  # Pull the next due SM-2 flashcard (JSON output for chat tutoring)
  python scripts/study_session.py next-card "<pack-file>" --json

  # Record the learner's self-rating (again | hard | good | easy)
  python scripts/study_session.py record-review "<pack-file>" --card-index 0 --rating good

  # Pull filtered quiz questions (easy | medium | hard)
  python scripts/study_session.py quiz-list "<pack-file>" --count 10 --difficulty hard --json
  ```
- During chat-based tutoring: ask one question or flashcard front at a time, wait for the user's answer, grade objectively with the explanation, record SM-2 progress for flashcards, and show a final A–F score report and weak-topic summary.

## Supporting Files

- **`references/study-pack-schema.md`** — Exact schema for all 12 study-pack sections, 6 quiz types, flashcards, exercises, and quality rubrics.
- **`references/agensi-tools.md`** — Dynamic `find_tools` discovery and execution patterns for Perplexity, Exa, Flux, and ElevenLabs on Agensi, plus offline fallbacks.
- **`references/output-templates.md`** — Markdown study guide and exported child `SKILL.md` templates.
- **`scripts/extract_source.py`** — Section-aware local extractor for Markdown/text, subtitles, PDFs, code repos, and `SKILL.md` directories.
- **`scripts/study_session.py`** — SM-2 spaced-repetition flashcard scheduler and quiz session helper (CLI + agent JSON mode).
- **`scripts/validate_pack.py`** — Structural validator for generated study packs and exported `SKILL.md` directories.
