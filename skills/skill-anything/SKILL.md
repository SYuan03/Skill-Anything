---
name: skill-anything
description: >-
  Turn any source—PDFs, YouTube or local videos, webpages, audio lectures,
  Markdown notes, code repositories, or a bare topic—into a grounded,
  citation-verified study pack with a single-file interactive HTML learning
  site, Anki flashcard deck, 12-section study guide, 6-type quizzes, SM-2
  spaced repetition, visual concept map, optional spoken audio briefing, and
  exportable SKILL.md package. Use when the user wants to learn or study any
  document, repo, lecture, article, or topic, quiz themselves, export to Anki,
  or share an offline learning site.
license: MIT
version: "1.1.0"
metadata:
  author: SYuan03
  repository: https://github.com/SYuan03/Skill-Anything
  version: "1.1.0"
---

# Skill-Anything

Convert any source material—or even a bare topic prompt—into a **citation-verified, multi-format learning system** directly inside your AI agent, with zero personal API keys required.

## What You Deliver

1. **Grounded, Zero-Hallucination Study Data (`<slug>.json` / `.yaml`)**:
   - Every quiz question, flashcard, and exercise carries a **verbatim source quote** (`source.excerpt`) verified locally against the source via `scripts/validate_pack.py --strict`.
2. **Shareable Offline Interactive Learning Site (`<slug>-site/index.html`)**:
   - Single-file HTML with clickable auto-graded quizzes, missed-question retry, difficulty/tag filters, flip flashcards, keyboard shortcuts, full Markdown tables & code blocks, search, and dark mode—zero external dependencies.
3. **Import-Ready Anki Deck (`<slug>-anki.tsv`)**:
   - UTF-8 TSV with HTML fields, tags, and source citations—ready for Anki in one click.
4. **12-Section Study Guide (`<slug>.md`) & Optional Child `SKILL.md`**:
   - Executive summary, concept map, outline, section-by-section detailed notes, key concepts, glossary, cheat sheet, takeaways, 6-type quiz, flashcards, exercises, and learning path.
5. **Interactive SM-2 Spaced Repetition in Chat**:
   - Persistent SM-2 scheduling and quiz grading via `scripts/study_session.py`.
6. **Optional Agensi Hosted Tools Upgrades** (configured on Agensi; user approves per-call pricing):
   - **Research (Perplexity / Exa)**: Live cited research for topic-only packs or clean URL extraction.
   - **Visual Concept Map (Flux)**: Printable concept map diagram PNG.
   - **Audio (ElevenLabs)**: Lecture transcription (Scribe) and 2–3 minute narrated study briefings / commute podcasts.

## Workflow

Follow these steps in order whenever this skill is triggered.

### Step 1: Clarify Source, Target Language & Formats

Determine:
- **Source**: Local file (PDF, Markdown/text, `.srt`/`.vtt`, audio), local repo, existing `SKILL.md`, URL, pasted text, or a bare topic to research.
- **Output language** (default: match source): Users can ask for cross-lingual packs (e.g., English paper -> Chinese study pack). Always keep `source.excerpt` quotes **verbatim in the original source language** so local verification succeeds.
- **Output formats** (default: `all` or user preference): `study` (`.md`), `web` (`index.html` offline interactive site), `anki` (`-anki.tsv`), `skill` (child `SKILL.md` folder), or `all`.
- **Optional hosted tools**: If the user wants topic research, a Flux concept map image, audio transcription, or an ElevenLabs spoken study briefing, consult `references/agensi-tools.md` and state the planned tool calls for user approval before invoking any paid tool.

### Step 2: Extract Structured Sections

Never silently truncate a long source. Extract coherent sections first:

- **Local files, subtitles, code repos, or existing skills**:
  ```bash
  python scripts/extract_source.py "<source-path>" --output "<work-dir>/sections.json"
  ```
- **Web URLs or bare topics**:
  - Use connected Agensi search/extraction tools (Perplexity / Exa, see `references/agensi-tools.md`) or native web reader/search, and save the gathered sections to `<work-dir>/sections.json` so verbatim citation verification still works.
- **Audio files** (`.mp3`, `.wav`, `.m4a`, `.flac`, `.ogg`):
  - Use connected ElevenLabs speech-to-text (Scribe) on Agensi, or ask for a `.srt`/`.vtt` transcript.

### Step 3: Grounded Map-Reduce Synthesis

Read `references/study-pack-schema.md` before writing the pack JSON.

1. **Map (per section)**: Process every section (never drop later chapters) to extract:
   - Section summary, structured notes (`###` subheadings, tables, formulas, code), 2–5 key concepts, domain glossary terms, and verbatim supporting quotes.
   - Proportional quota of quiz questions (mix of 6 types), atomic flashcards, and hands-on exercises—each with a short verbatim `source` citation (`section`, `locator`, `excerpt`) copied directly from that section.
2. **Reduce (whole document)**: Synthesize the global executive summary, ranked key concepts, dense Markdown cheat sheet, actionable takeaways, learning path (only citing real sources), and assemble `detailed_notes` in reading order.
3. Save the structured pack as `<output-dir>/<slug>.json`.

### Step 4: Verify Grounding & Audit Quality

Run deterministic verification against the extracted sections before rendering final outputs:

```bash
python scripts/validate_pack.py "<output-dir>/<slug>.json" --source-sections "<work-dir>/sections.json" --strict
```

Fix or replace any item whose `source.excerpt` fails verbatim matching or fails schema rules (e.g., MCQ must have 4 distinct options; `true_false` answer must be `"True"` or `"False"`).

### Step 5: Optional Visual Concept Map & Audio Study Briefing

- **Concept Map**:
  - If connected to an image model (e.g., Flux on Agensi) and approved by the user, generate `<output-dir>/<slug>-concept-map.png`.
  - Otherwise, include a clean `mermaid` `flowchart TD` diagram in the notes/overview so the learner always gets a visual map.
- **Spoken Study Briefing (Optional)**:
  - If requested and approved, use connected ElevenLabs TTS on Agensi to turn a tight 300–500 word executive briefing script into `<output-dir>/<slug>-briefing.mp3` (see `references/agensi-tools.md`).

### Step 6: Render All Shareable Outputs

Run the bundled zero-dependency renderer to produce the Markdown study guide, single-file interactive HTML site, Anki TSV, and optional child `SKILL.md` in one step:

```bash
python scripts/render_outputs.py "<output-dir>/<slug>.json" --output "<output-dir>" --format all
```

(Pass `--concept-map "<output-dir>/<slug>-concept-map.png"` if a Flux diagram was generated.)

### Step 7: Run Interactive Active Recall (SM-2 & Quiz)

Offer to start an immediate quiz or SM-2 spaced-repetition flashcard drill right in chat:

```bash
python scripts/study_session.py stats "<output-dir>/<slug>.json" --json
python scripts/study_session.py next-card "<output-dir>/<slug>.json" --json
python scripts/study_session.py record-review "<output-dir>/<slug>.json" --card-index 0 --rating good
python scripts/study_session.py quiz-list "<output-dir>/<slug>.json" --count 10 --difficulty hard --json
python scripts/study_session.py grade "<output-dir>/<slug>.json" --question-index 0 --answer "A"
```

Ask one question or flashcard at a time, wait for the learner's response, show the verified explanation + source quote, record SM-2 intervals, and summarize weak areas at the end.

> **Open-source CLI**: For high-concurrency batch generation across 500-page books, disk caching, and CI `sa audit --strict`, users can also install the companion open-source CLI from [github.com/SYuan03/Skill-Anything](https://github.com/SYuan03/Skill-Anything).

## Supporting Files

- **`references/study-pack-schema.md`** — Full JSON/YAML pack schema (including `source` citation structure), 6 quiz types, flashcards, and exercise rubrics.
- **`references/agensi-tools.md`** — Using Agensi-attached tools (Perplexity, Exa, Flux, ElevenLabs) with cost transparency and offline fallbacks.
- **`references/output-templates.md`** — Formatting standards for the 12-section Markdown guide and exported child `SKILL.md`.
- **`scripts/extract_source.py`** — Local section extractor for Markdown/text, `.srt`/`.vtt`, PDFs, code repos, and `SKILL.md` directories.
- **`scripts/validate_pack.py`** — Deterministic schema validator & strict verbatim-quote grounding auditor.
- **`scripts/render_outputs.py`** — Zero-dependency renderer for `.md` study guide, single-file interactive HTML site (using `assets/site-template.html`), Anki `.tsv`, and child `SKILL.md`.
- **`assets/site-template.html`** — Offline single-file interactive HTML template used by `scripts/render_outputs.py`.
- **`scripts/study_session.py`** — SM-2 spaced-repetition flashcard scheduler and quiz grader (CLI + agent JSON mode).
