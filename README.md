<p align="center">
  <img src="https://raw.githubusercontent.com/SYuan03/Skill-Anything/main/assets/banner.svg" alt="Skill-Anything — Any Source to Study Packs and Agent Skills" width="960"/>
</p>

<p align="center">
  <a href="https://pypi.org/project/skill-anything/"><img src="https://img.shields.io/pypi/v/skill-anything?style=for-the-badge&color=22c55e" alt="PyPI"/></a>
  <a href="https://www.agensi.io/skills/skill-anything-any-source-to-verified-study-pack-site"><img src="https://img.shields.io/badge/Agensi_Marketplace-Free_Skill-6366f1?style=for-the-badge" alt="Try Free on Agensi"/></a>
  <a href="https://syuan03.github.io/Skill-Anything/assets/live-demo/index.html"><img src="https://img.shields.io/badge/live_demo-try_study_pack-2dd4bf?style=for-the-badge" alt="Live Interactive Study Pack Demo"/></a>
  <a href="https://www.python.org"><img src="https://img.shields.io/badge/python-3.10+-3b82f6?style=for-the-badge" alt="Python"/></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-22c55e?style=for-the-badge" alt="License"/></a>
</p>

<p align="center">
  <a href="https://github.com/SYuan03/Skill-Anything/stargazers"><img src="https://img.shields.io/github/stars/SYuan03/Skill-Anything?style=for-the-badge&color=f59e0b" alt="Stars"/></a>
  <a href="https://github.com/SYuan03/Skill-Anything/commits"><img src="https://img.shields.io/github/last-commit/SYuan03/Skill-Anything?style=for-the-badge&color=6366f1" alt="Last Commit"/></a>
  <a href="#output-structure"><img src="https://img.shields.io/badge/outputs-5_formats-f59e0b?style=for-the-badge" alt="5 Output Formats"/></a>
  <a href="#quiz-types"><img src="https://img.shields.io/badge/quiz-6_types-a855f7?style=for-the-badge" alt="6 Quiz Types"/></a>
</p>

<p align="center">
  <strong>Turn any PDF, video, webpage, audio lecture, Markdown note, GitHub repo, or <code>SKILL.md</code> into a citation-verified study pack, single-file offline interactive learning site, Anki deck, and reusable Agent Skill.</strong>
</p>

<p align="center">
  <a href="https://syuan03.github.io/Skill-Anything/assets/live-demo/index.html"><strong>▶ Try the Live Interactive Study Pack</strong></a> •
  <a href="https://www.agensi.io/skills/skill-anything-any-source-to-verified-study-pack-site"><strong>Try Free on Agensi</strong></a> •
  <a href="https://syuan03.github.io/Skill-Anything/">Landing Page</a> •
  <a href="#quick-start">Quick Start</a> •
  <a href="#use-skill-anything-itself-as-an-agent-skill-claude-code--codex--cursor--agensi">Agent Skill</a> •
  <a href="#cli-reference">CLI</a> •
  <a href="#python-api">Python API</a>
</p>

---

## 30-Second Start

```bash
pip install "skill-anything[all]"

# Works out of the box with DeepSeek, OpenAI, Qwen, Kimi, OpenRouter, Ollama & vLLM
export DEEPSEEK_API_KEY="sk-..."      # or OPENAI_API_KEY
sa doctor --ping

# Generate everything at once: 12-section study guide, offline HTML site, Anki TSV & SKILL.md
sa auto paper.pdf --format all --lang zh

# Verify every quiz, flashcard, and exercise against verbatim source quotes
sa audit output/paper.yaml --strict

# Package a zero-dependency offline HTML learning site + ready-to-send ZIP
sa share output/paper.yaml
```

> **Prefer using it directly inside Claude Code, Cursor, Codex, or Agensi with zero API keys?**
> Try it free on [**Agensi Marketplace**](https://www.agensi.io/skills/skill-anything-any-source-to-verified-study-pack-site) ([Creator Profile](https://www.agensi.io/creators/syuan03)), or copy [`skills/skill-anything/`](skills/skill-anything/SKILL.md) into `~/.claude/skills/` or `~/.cursor/skills/`.

---

## Highlights

- **Verifiable citations & strict audit (`sa audit --strict`)** — Every LLM-generated quiz question, flashcard, and exercise requires a verbatim quote checked against the source text (tolerant of PDF curly quotes, dashes, and inline Markdown without weakening anti-hallucination verification).
- **Single-file offline HTML learning site (`sa share` / `--format web`)** — Zero external CDN/scripts; clickable **offline vector SVG Concept Map**, clickable auto-graded MCQ/T-F/scenario quizzes with balanced A–D options and missed-question retry, 3D flip flashcards with tag/due filters and confidence ratings, keyboard shortcuts, Markdown tables & code blocks, native CJK typography, live search, and dark mode.
- **Academic PDF & long-source intelligence** — Automatically strips unbookmarked `References` / `Bibliography` backmatter (saving 30%+ tokens and noise), tracks true per-chunk page numbers past overlap, generates localized LLM chapter outlines, deduplicates overlapping exercises/cards across split windows, and uses section-aware map-reduce with atomic disk caching.
- **Cross-lingual study packs (`--lang / -l`) & CJK support** — Generate notes, outlines, quizzes, and flashcards in any target language (e.g. English paper → `--lang zh` Chinese pack) while preserving verbatim source-language evidence quotes and CJK sentence/chunk boundaries.
- **First-class DeepSeek & OpenAI-compatible support (`sa doctor`)** — Auto-detects `DEEPSEEK_API_KEY`, `DASHSCOPE_API_KEY`, `MOONSHOT_API_KEY`, and `OPENROUTER_API_KEY`; supports `deepseek-chat` + `deepseek-reasoner` two-tier routing, hybrid thinking auto `max_tokens` expansion (`SKILL_ANYTHING_DISABLE_THINKING=1` for DeepSeek V4 / Qwen3 vLLM), resilient `503`/`429` retries, native `NO_PROXY` support, LaTeX-tolerant JSON repair, token/cache/reasoning usage stats, and automatic Mermaid concept maps on text-only APIs.
- **Portable everywhere (`--format all`) & Live Agent Skill** — Emits 12-section Markdown guide, structured YAML, offline HTML site, import-ready Anki TSV (`--format anki`), and `SKILL.md` packages (`sa lint`, `sa package`, `sa import-skill`), plus a live free listing on [Agensi Marketplace](https://www.agensi.io/skills/skill-anything-any-source-to-verified-study-pack-site).

---

## Release History

<a id="v050"></a>

<details open><summary><b>v0.5.0 — First-Class DeepSeek, Academic PDF Intelligence & Offline SVG Concept Map</b> (<a href="RELEASE_NOTES_v0.5.0.md">Release Notes</a>)</summary>

- **DeepSeek & OpenAI-compatible first-class stack**: Zero-config `DEEPSEEK_API_KEY` / `DASHSCOPE_API_KEY` / `MOONSHOT_API_KEY` / `OPENROUTER_API_KEY`, `sa doctor [--ping]`, `deepseek-chat` + `deepseek-reasoner` routing, hybrid thinking auto `max_tokens` expansion + `SKILL_ANYTHING_DISABLE_THINKING=1`, resilient `503`/`429` retries, native `NO_PROXY`, LaTeX-tolerant JSON repair, and `prompt_cache_hit_tokens` / `reasoning_tokens` reporting.
- **Academic PDF & quality upgrades**: Automatic unbookmarked `References` backmatter stripping, true per-chunk page tracking, localized LLM Outline summaries, MCQ Option-A bias elimination, multilingual near-duplicate filtering, and automatic Mermaid concept maps on text-only APIs.
- **Offline Interactive Site v2**: Clickable, theme-aware 100% offline SVG Concept Map in Overview + native CJK font stack.
- **Live on Agensi Marketplace**: Free one-click Agent Skill live at [agensi.io/skills/skill-anything-any-source-to-verified-study-pack-site](https://www.agensi.io/skills/skill-anything-any-source-to-verified-study-pack-site).

</details>

<a id="v041"></a>

<details><summary><b>v0.4.1 — Trust, Coverage & Interactive Polish</b> (<a href="RELEASE_NOTES_v0.4.1.md">Release Notes</a>)</summary>

- Every LLM-generated quiz question, flashcard, and exercise must include a verbatim source quote verified against the supplied text; citations survive YAML round-trips and render across Markdown, offline HTML sites, Anki cards, and exported Skill assets.
- Oversized chapters split into ordered prompt windows instead of silently discarding text after 5–6K characters.
- `sa audit pack.yaml --strict [--json]` provides a deterministic CI gate for citation coverage, duplicates, malformed options, and missing answers/solutions.
- Upgraded single-file HTML learning site (`WebExporter`) with clickable auto-graded quiz mode, missed-question retry, flashcard tag/due filters, keyboard shortcuts, full Markdown tables & fenced code blocks, and live search match counts.
- Added `--lang / -l` (`SKILL_ANYTHING_LANG`) cross-lingual output and CJK sentence/chunk splitting (`。！？`), plus `sa package` for clean marketplace `.zip` bundles and Agent Skill `v1.1.0` (`skills/skill-anything/`).
- GitHub Actions tests Python 3.10–3.13, runs Ruff, and builds a wheel on every push and PR.

```bash
sa audit output/transformer-learning-pack.yaml --strict
sa audit output/transformer-learning-pack.yaml --strict --json
```

</details>

<a id="v04"></a>

<details><summary><b>v0.4 — Share & Learn (Offline Web Site + Anki Export)</b> (<a href="RELEASE_NOTES_v0.4.md">Release Notes</a>)</summary>

> Turn any study pack into something you can actually hand to another person — no Python, API key, or internet connection required.

- **Offline interactive learning site** — single self-contained `index.html` with searchable notes, glossary, quiz mode, flip cards, exercises, dark mode, printing, and `localStorage` progress.
- **One-command share bundle** — `sa share pack.yaml` creates the site plus a ready-to-send ZIP deployable directly to GitHub Pages, Cloudflare Pages, or Netlify.
- **Anki integration** — `--format anki` exports flashcards *and* quiz questions as an import-ready UTF-8 TSV with HTML fields and tags.
- **Real `--format all`** — produces the study guide, structured YAML, agent Skill, offline site, and Anki deck together.

```bash
sa share output/transformer-learning-pack.yaml
sa repo . --format all
sa export output/transformer-learning-pack.yaml --format web
sa export output/transformer-learning-pack.yaml --format anki
```

</details>

<a id="whats-new-in-v03"></a>

<details><summary><b>v0.3 — Long Sources, Map-Reduce, Concurrency & Disk Cache</b> (<a href="RELEASE_NOTES_v0.3.md">Release Notes</a>)</summary>

- **Section-aware parsing** across every source type (PDF outline, heading-split text/web, 5-min video/audio buckets, per-file repo sections).
- **Map-reduce knowledge generation** — per-section map calls + global reduce call; `detailed_notes` assembled deterministically with zero truncation.
- **Per-section quota allocation** — largest-remainder weighting guarantees every chapter gets quiz, flashcard, and exercise coverage.
- **Concurrent execution + atomic disk cache** — `--concurrency / -c` (default 6), `--no-cache`, and two-tier `SKILL_ANYTHING_MODEL_FAST` / `SKILL_ANYTHING_MODEL_SMART` routing.

A 12-chapter distributed-systems primer processed end-to-end with `--concurrency 6` (`sa text dist-systems-book.md --format all`) produced 13 outline entries, 15 key concepts, 62 glossary terms, 30 quiz questions, 40 flashcards, and 10 exercises with **every chapter (1–12) represented**:

| Chapter | Quiz | Flash | Exer |
|:--------|-----:|------:|-----:|
| 1. Define a distributed system | 6 | 11 | 1 |
| 2. The Eight Fallacies | 3 | 4 | 1 |
| 3. Consistency Models | 9 | 8 | 3 |
| 4. CAP and PACELC | 3 | 3 | 1 |
| 5. Consensus | 2 | 3 | 1 |
| 6. Replication | 4 | 5 | 3 |
| 7. Partitioning | 2 | 2 | 2 |
| 8. CRDTs | 1 | 0 | 0 |
| 9. Failure detection | 4 | 6 | 0 |
| 10. Time & clocks | 4 | 5 | 2 |
| 11. Messaging semantics | 1 | 0 | 0 |
| 12. Observability | 1 | 1 | 1 |

</details>

<a id="whats-new-in-v02"></a>

<details><summary><b>v0.2 — Repo-to-Skill Toolchain (`sa repo`, `sa import-skill`, `sa lint`)</b></summary>

- `sa repo <path-or-github-url>` scans a local or public GitHub repo and builds an onboarding-ready study pack.
- `sa import-skill <dir-or-skill-md>` restores an existing `SKILL.md` package back into a reusable YAML/study pack.
- `sa lint <dir-or-skill-md>` validates frontmatter, referenced files, and asset integrity before publishing.

<p align="center">
  <img src="assets/v02-demo.svg" alt="Skill-Anything v0.2 mini demo showing sa repo, sa import-skill, and sa lint" width="960"/>
</p>

<p align="center">
  <img src="assets/v02-case-study-guide.png" alt="Study Guide output preview for the Transformer Architecture case" width="960"/>
  <br/>
  <sub>Case 1: full 12-section study guide for Transformer Architecture.</sub>
</p>

<p align="center">
  <img src="assets/v02-case-skill-export.png" alt="SKILL.md export preview for the Transformer Architecture case" width="960"/>
  <br/>
  <sub>Case 2: the same pack exported as a reusable SKILL.md directory with references, assets, and scripts.</sub>
</p>

</details>

---

## Why Skill-Anything?

AI agents are getting smarter, but **humans still learn the same broken way** — read, forget, re-read, forget again. Research shows passive reading retains ~10% of information, while active recall (quizzes, flashcards, spaced repetition) pushes retention to 80%+. Creating those materials manually? Nobody has time.

**Skill-Anything automates the entire pipeline.** One command. Any source. Structured study pack by default, optional AI skill export when you need it.

| Pain Point | How Skill-Anything Solves It |
|:-----------|:-----------------------------|
| **Passive reading** — read once, forget in a week | 12-section study guide auto-generated with structured notes, cheat sheet, and concept map |
| **No active recall** — no quizzes, no testing | 6 quiz types (MCQ, scenario, comparison, ...) with detailed explanations and A-F grading |
| **No spaced repetition** — no flashcards, no review schedule | Auto-generated flashcards with multi-round CLI review mode |
| **Manual note-taking** — hours of summarizing | AI-powered knowledge extraction — glossary, key concepts, takeaways in seconds |
| **No learning path** — what to study next? | Prerequisites + next steps + recommended resources auto-generated |
| **Source-locked** — knowledge stuck in one format | Any source → structured YAML — reusable across tools and workflows |

---

## Positioning

Skill-Anything has **two layers of output**:

1. **Study Pack (default)**: a structured learning package built from raw source material
2. **Agent Skill Export (optional)**: a `SKILL.md` directory generated from that pack for Claude Code, Cursor, or Codex

That distinction matters:

- A PDF, video, or webpage is **not** a skill by itself
- Skill-Anything first turns it into a **study pack**: notes, quiz, flashcards, exercises, glossary, and structured YAML
- If you want, that pack can then be exported into an **agent-ready skill artifact**

If you remember only one sentence, remember this:

> **Skill-Anything converts source material into a reusable study pack, and can optionally export that pack as an AI-tool-compatible skill.**

---

## Demo

<p align="center">
  <img src="https://raw.githubusercontent.com/SYuan03/Skill-Anything/main/assets/demo-hq.gif" alt="Skill-Anything Demo — Generation Pipeline & Interactive Quiz" width="960"/>
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/SYuan03/Skill-Anything/main/assets/demo.png" alt="Skill-Anything Output Preview" width="960"/>
</p>

<p align="center">
  <b><a href="https://syuan03.github.io/Skill-Anything/assets/live-demo/index.html">▶ Try the Live Interactive Study Pack (Real WebExporter Output)</a></b>
  &nbsp;&nbsp;|&nbsp;&nbsp;
  <b><a href="https://syuan03.github.io/Skill-Anything/assets/demo.html">▶ Open CLI Pipeline Walkthrough</a></b>
  <br/>
  <sub>Click through a real citation-verified Transformer Architecture study pack with auto-graded quiz, flip cards, Markdown tables, code blocks, search, and dark mode — zero external dependencies.</sub>
</p>

The demo showcases:

- **Generation Pipeline** — `sa auto transformer-paper.pdf` extracts, generates, and outputs a complete study pack
- **Interactive Quiz** — Hard-difficulty quiz with scenario, comparison, and fill-in-the-blank questions
- **Output Explorer** — Browse the 12-section study guide, key concepts, glossary, flashcards, and exercises

<details><summary><b>Run the interactive demo locally</b></summary>

```bash
git clone https://github.com/SYuan03/Skill-Anything.git
open Skill-Anything/assets/demo.html      # macOS
xdg-open Skill-Anything/assets/demo.html  # Linux
```

</details>

---

## Quick Start

### 1. Install

Install directly from **PyPI**:

```bash
pip install "skill-anything[all]"
```

<details><summary><b>Minimal PyPI install (choose only what you need)</b></summary>

```bash
pip install skill-anything            # core only (text / repo / skill sources)
pip install "skill-anything[pdf]"     # + PDF support (pdfplumber)
pip install "skill-anything[video]"   # + video support (youtube-transcript-api)
pip install "skill-anything[web]"     # + web support (beautifulsoup4)
pip install "skill-anything[audio]"   # + audio support (openai-whisper)
pip install "skill-anything[all]"     # everything
```

</details>

<details><summary><b>Install from source (for local development)</b></summary>

```bash
git clone https://github.com/SYuan03/Skill-Anything.git
cd Skill-Anything
pip install -e ".[all,dev]"
```

</details>

### 2. Configure LLM

```bash
cp .env.example .env
# Edit .env — set your API key and model
```

Skill-Anything works with **any OpenAI-compatible API** and auto-detects native provider keys:

| Provider | Zero-Config Env Var / `API_BASE` | Example Model |
|:---------|:---------------------------------|:--------------|
| **DeepSeek** | `DEEPSEEK_API_KEY` (auto `api.deepseek.com/v1`) | `deepseek-chat` / `deepseek-reasoner` |
| **OpenAI** | `OPENAI_API_KEY` (`https://api.openai.com/v1`) | `gpt-4o` / `gpt-4o-mini` |
| **Qwen (DashScope)** | `DASHSCOPE_API_KEY` (auto DashScope endpoint) | `qwen-plus` / `qwen-max` |
| **Moonshot / Kimi** | `MOONSHOT_API_KEY` | `moonshot-v1-8k` |
| **Ollama (local)** | `SKILL_ANYTHING_API_BASE=http://localhost:11434/v1` | `llama3` |

```bash
# Quick DeepSeek two-tier combo (fast parallel map + R1 global synthesis)
export DEEPSEEK_API_KEY=sk-your-key
export SKILL_ANYTHING_MODEL_FAST=deepseek-chat
export SKILL_ANYTHING_MODEL_SMART=deepseek-reasoner

# Verify provider, models, JSON mode, and parsers before running
sa doctor --ping
```

> **No API key?** Skill-Anything still works — it falls back to rule-based generation. All features function, just with lower quality.

### 3. Generate a Study Pack

```bash
sa pdf textbook.pdf                                    # PDF → Study Pack
sa video https://www.youtube.com/watch?v=dQw4w9WgXcQ   # Video → Study Pack
sa web https://example.com/article                     # Webpage → Study Pack
sa text notes.md                                       # Text → Study Pack
sa audio lecture.mp3                                   # Audio → Study Pack
sa repo .                                              # Local repo → Study Pack
sa repo https://github.com/openai/openai-python        # Public GitHub repo → Study Pack
sa auto anything                                       # Auto-detect source type
```

### 3.5. v0.2 Fast Paths

```bash
sa repo . --format all                                # repo -> study pack + SKILL.md export
sa import-skill ./external-skill --format study       # existing skill -> YAML + study guide
sa lint ./external-skill                              # validate before re-exporting or sharing
```

### 4. Import or Validate Existing Skills

```bash
sa import-skill ./output/my-skill --format study
sa lint ./output/my-skill
```

### 5. Learn Interactively

```bash
sa quiz output/my-skill.yaml       # Take an interactive quiz (6 types, graded A-F)
sa review output/my-skill.yaml     # Flashcard review (multi-round spaced repetition)
sa info output/my-skill.yaml       # View full pack details
```

### 6. Export as an AI Skill When Needed

```bash
sa export output/my-skill.yaml --format skill
sa auto textbook.pdf --format all
```

### 7. Share It or Move It to Anki

```bash
# Builds output/my-skill-site/index.html and a ready-to-send ZIP
sa share output/my-skill.yaml

# Import the generated TSV from Anki's File → Import menu
sa export output/my-skill.yaml --format anki
```

---

## Output Structure

Every source generates a **study pack** by default. The same pack can also become an agent
Skill, an offline interactive site, or an Anki deck.

### Study Format (default)

```
output/
├── my-skill.yaml              # Structured pack data (quiz/review/info commands use this)
├── my-skill.md                # Complete study guide (12 sections, read directly)
└── my-skill-concept-map.png   # AI-generated visual concept map
```

### Agent Skill Format (`--format skill`)

```
output/my-skill/
├── SKILL.md                   # Claude Code / Cursor / Codex compatible
├── references/                # Detailed notes, glossary, learning path
├── assets/                    # Quiz, flashcards, exercises (YAML), concept map
└── scripts/                   # Standalone quiz runner
```

### Offline Web Format (`--format web`)

```
output/my-skill-site/
└── index.html                 # Complete app + content; no server or internet required
```

Open the file directly, send it to someone, or deploy the directory to any static host.
Quiz and flashcard progress is stored in that browser's `localStorage`.

### Anki Format (`--format anki`)

```
output/my-skill-anki.tsv       # Flashcards + quiz questions + topic/type/difficulty tags
```

In Anki, choose **File → Import** and select the TSV. Separator, HTML mode, and column names
are embedded in the file, so no add-on is required.

> Use `--format all` to generate the study pack, agent Skill, web site, and Anki deck at once.

### The 12-Section Study Guide

The `.md` file is a self-contained learning package:

| # | Section | Description |
|:-:|:--------|:------------|
| 1 | **Summary** | Core thesis, methodology, and conclusions — not a surface-level rehash |
| 2 | **Concept Map** | AI-generated visual diagram showing how concepts relate |
| 3 | **Outline** | Timestamped structure (video), page map (PDF), or section breakdown (text) |
| 4 | **Detailed Notes** | Hierarchical, thorough notes — read these instead of the source |
| 5 | **Key Concepts** | 10-15 core ideas, ordered foundational → advanced |
| 6 | **Glossary** | 15-25 domain terms with precise definitions + cross-references |
| 7 | **Cheat Sheet** | One-page quick reference — print it, pin it to your wall |
| 8 | **Takeaways** | Actionable next steps — what to *do* with this knowledge |
| 9 | **Quiz** | 20-40 questions across 6 cognitive levels |
| 10 | **Flashcards** | 25-50 spaced-repetition cards for long-term retention |
| 11 | **Exercises** | Hands-on tasks: analysis, design, implementation, critique |
| 12 | **Learning Path** | Prerequisites + next steps + recommended books, courses, and tools |

### YAML Data Format

The `.yaml` file contains the full structured data, consumable by `sa quiz`, `sa review`, `sa info`, or any downstream tool:

```yaml
 title: "Transformer Learning Pack"
source_type: pdf
source_ref: "transformer-paper.pdf"
summary: "..."
detailed_notes: "..."
key_concepts:
  - "Self-attention mechanism"
  - "Multi-head attention"
  - ...
glossary:
  - term: "Attention"
    definition: "A mechanism that computes relevance weights..."
    related_terms: ["Self-Attention", "Cross-Attention"]
  - ...
quiz_questions:
  - question: "What is the purpose of positional encoding?"
    options: ["A) ...", "B) ...", "C) ...", "D) ..."]
    answer: "B) ..."
    explanation: "..."
    difficulty: medium
    type: multiple_choice
  - ...
flashcards:
  - front: "Why divide by sqrt(d_k) in scaled dot-product attention?"
    back: "Large dot products push softmax into vanishing gradient regions..."
    tags: ["attention", "math"]
  - ...
practice_exercises:
  - title: "Implement Multi-Head Attention"
    description: "..."
    difficulty: hard
    hints: [...]
    solution: "..."
  - ...
learning_path:
  prerequisites: [...]
  next_steps: [...]
  resources: [...]
```

---

## Skill Export

Skill-Anything can export the generated pack as a **SKILL.md directory** — the format used by **Claude Code**, **Cursor**, and **Codex**.

This is the key mental model:

- `study` is for **humans learning from the material**
- `skill` is for **AI tools loading the material as a reusable artifact**
- `web` is for **sharing an interactive, installation-free learning site**
- `anki` is for **spaced repetition in the Anki ecosystem**
- `all` is for teams or workflows that want every output

### Generate as Agent Skill Export

```bash
# Generate from any source and export directly as a skill
sa auto paper.pdf --format skill
sa pdf textbook.pdf --format skill
sa web https://example.com/article --format skill

# Or export an existing pack
sa export output/my-skill.yaml --format skill

# Generate every output format
sa auto paper.pdf --format all
```

### Skill Directory Structure

```
output/my-skill/
├── SKILL.md              # Frontmatter + core knowledge (key concepts, cheat sheet, takeaways)
├── references/
│   ├── detailed-notes.md # Comprehensive structured notes
│   ├── glossary.md       # Domain terms and definitions
│   └── learning-path.md  # Prerequisites, next steps, resources
├── assets/
│   ├── quiz.yaml         # 20-40 quiz questions (6 types, 3 difficulty levels)
│   ├── flashcards.yaml   # 25-50 spaced-repetition cards
│   ├── exercises.yaml    # Hands-on practice exercises
│   └── concept-map.png   # AI-generated visual concept map
└── scripts/
    └── quiz.py           # Standalone CLI quiz runner
```

### Use as AI Skill

```bash
# Claude Code
cp -r output/my-skill/ ~/.claude/skills/

# Cursor
cp -r output/my-skill/ ~/.cursor/skills/

# Project-level (any tool)
cp -r output/my-skill/ .claude/skills/
```

The generated `SKILL.md` follows the standard format with YAML frontmatter (`name`, `description`, `version`) and uses progressive disclosure: compact core knowledge in `SKILL.md`, detailed references and structured assets alongside it.

### Use Skill-Anything Itself as an Agent Skill (Claude Code / Codex / Cursor / Agensi)

Skill-Anything ships as a ready-to-install **Agent Skill (`v1.1.0`)** at [`skills/skill-anything/`](skills/skill-anything/SKILL.md), so users can run the entire citation-verified study-pack workflow **straight from their AI agent without configuring personal API keys**:

- **Zero-key core workflow**: The host agent executes section-aware map-reduce synthesis using bundled zero-dependency Python scripts for source extraction (`scripts/extract_source.py`), strict verbatim-quote grounding verification (`scripts/validate_pack.py --strict`), multi-format rendering into `.md`, interactive single-file HTML site, Anki `.tsv`, and child `SKILL.md` (`scripts/render_outputs.py`), and SM-2 spaced repetition + quiz grading (`scripts/study_session.py`).
- **Agensi hosted tools integration (live & free)**: Available directly on [**Agensi Marketplace**](https://www.agensi.io/skills/skill-anything-any-source-to-verified-study-pack-site) ([Creator Storefront](https://www.agensi.io/creators/syuan03)) with optional hosted tools (**Perplexity**, **Exa**, **Flux**, **ElevenLabs**) for live topic research, visual concept maps, lecture transcription, and narrated study briefings — transparent per-call user approval and zero external API accounts.

```bash
# Install locally into Claude Code / Cursor / Codex
cp -r skills/skill-anything ~/.claude/skills/
cp -r skills/skill-anything ~/.cursor/skills/

# Validate & package as a clean marketplace .zip (e.g. for Agensi)
sa lint skills/skill-anything
sa package skills/skill-anything -o dist/skill-anything.zip
```

---

## Quiz Types

6 question types designed to test different cognitive levels:

| Type | Cognitive Level | Example |
|:-----|:----------------|:--------|
| **Multiple Choice** | Remember | "Which algorithm does X?" — 4 options with plausible distractors |
| **True / False** | Understand | "Statement: X always implies Y" — precise, testable claims |
| **Fill in the Blank** | Remember | "The attention formula is softmax(QK^T / ___)" |
| **Short Answer** | Analyze | "Explain why X matters for Y" — 2-3 sentence response |
| **Scenario** | Apply | "You're building X with constraint Y. What approach?" |
| **Comparison** | Evaluate | "Compare method A vs B for task Z — trade-offs?" |

Example quiz session:

```
$ sa quiz output/transformer.yaml --difficulty hard --count 10

--- Q1/10 ---  HARD  (Scenario)

  You're designing a search engine where queries are short
  but documents are long. How would you adapt the standard
  Transformer attention for efficiency?

  Answer > Use cross-attention with query as Q, chunked docs as K/V...

  Reference answer: Apply asymmetric attention — short queries attend
  to long documents via cross-attention with linear-complexity
  approximations like Linformer or chunked processing...

  Did you get it right? (y/n) > y

╔═══════════════════════════════════╗
║  Score: 9/10 (90%)  Grade: A      ║
╚═══════════════════════════════════╝
```

---

## Supported Sources

### PDF

- Extracts text page-by-page with layout-aware parsing
- Backend priority: `pdfplumber` → `pymupdf` (fitz) → `pypdf`
- Chapters/sections auto-detected from content structure
- Install: `pip install skill-anything[pdf]`

### Video

- **YouTube URLs**: Auto-fetches transcript via `youtube-transcript-api` or `yt-dlp`
- **Local subtitle files**: `.srt` and `.vtt` formats
- **Local video files**: Requires a `.srt`/`.vtt` file alongside (use [Whisper](https://github.com/openai/whisper) to generate)
- Timestamps preserved in the generated outline
- Install: `pip install skill-anything[video]`

### Webpage

- Fetches and extracts article content from any URL
- Uses `BeautifulSoup` for clean text extraction, with regex fallback
- Page title auto-detected for the generated pack
- Install: `pip install skill-anything[web]`

### Audio

- Transcribes audio files using **local Whisper** or **OpenAI Whisper API**
- Supported formats: `.mp3`, `.wav`, `.m4a`, `.aac`, `.flac`, `.ogg`, `.wma`
- Local Whisper is tried first (free, offline); falls back to Whisper API if not installed
- Timestamps preserved in the generated outline
- Install: `pip install skill-anything[audio]` (for local Whisper)
- Or just set `SKILL_ANYTHING_API_KEY` to use the Whisper API without installing the model

### Text / Markdown

- Reads any UTF-8 text file (`.txt`, `.md`, etc.)
- Also accepts inline text strings directly
- Sections detected from headings and structure
- No extra dependencies needed

### Repo

- Accepts a local repository path or a public GitHub repo URL
- Uses a **docs-first** scan: README, docs, manifests/config, then a small slice of key source files
- Designed for onboarding packs, architecture summaries, glossary extraction, and contributor quizzes

### Skill Import / Lint

- `sa import-skill` restores an existing `SKILL.md` package back into a reusable YAML/study pack
- `sa lint` checks frontmatter, referenced files, and asset YAML integrity before sharing or re-exporting
- Useful for normalizing and validating externally created skills

### Auto-Detection

`sa auto <source>` determines the type automatically:

| Input Pattern | Detected As |
|:-------------|:------------|
| `*.pdf` | PDF |
| Local directory with `SKILL.md` | Skill package |
| Local directory without `SKILL.md` | Repo |
| GitHub repo URL (`github.com/<owner>/<repo>`) | Repo |
| YouTube URL (`youtube.com`, `youtu.be`) | Video |
| `http://` / `https://` | Webpage |
| `SKILL.md` | Skill package |
| `*.mp4`, `*.mkv`, `*.srt`, `*.vtt`, etc. | Video |
| `*.mp3`, `*.wav`, `*.m4a`, `*.aac`, `*.flac`, `*.ogg`, `*.wma` | Audio |
| Everything else | Text |

---

## CLI Reference

### Source Conversion Commands

| Command | Description | Example |
|:--------|:------------|:--------|
| `sa pdf <file>` | PDF → study pack | `sa pdf textbook.pdf` |
| `sa video <src>` | YouTube URL / subtitle file → study pack | `sa video https://youtu.be/xxx` |
| `sa web <url>` | Webpage → study pack | `sa web https://example.com/post` |
| `sa text <src>` | Text / Markdown → study pack | `sa text notes.md` |
| `sa audio <file>` | Audio → study pack (transcribe + generate) | `sa audio lecture.mp3` |
| `sa repo <src>` | Local repo / public GitHub repo → study pack | `sa repo .` |
| `sa auto <src>` | Auto-detect source type → study pack | `sa auto paper.pdf` |

### Interactive Commands

| Command | Description | Example |
|:--------|:------------|:--------|
| `sa quiz <yaml>` | Interactive quiz (6 types, graded A-F) | `sa quiz x.yaml -n 10 -d hard` |
| `sa review <yaml>` | Flashcard review (multi-round repetition) | `sa review x.yaml -n 20` |
| `sa info <yaml>` | View generated pack details | `sa info x.yaml --json` |
| `sa share <yaml>` | Build an offline web site and ready-to-send ZIP | `sa share x.yaml -o ./share/` |
| `sa audit <yaml>` | Check structure and source-evidence coverage | `sa audit x.yaml --strict` |

### Export Command

| Command | Description | Example |
|:--------|:------------|:--------|
| `sa export <yaml>` | Export YAML as study, skill, web, Anki, or all | `sa export x.yaml -f web` |
| `sa import-skill <src>` | Import an existing `SKILL.md` package back into a study pack | `sa import-skill ./my-skill` |
| `sa lint <src>` | Validate a skill package for Agent Skills / Agensi compliance | `sa lint ./my-skill` |
| `sa package <src>` | Lint and bundle a skill directory into a clean `.zip` archive | `sa package skills/skill-anything -o dist/skill-anything.zip` |

### Utility

| Command | Description |
|:--------|:------------|
| `sa doctor` | Inspect LLM provider config, models, and optional parsers (`--ping` tests connectivity) | `sa doctor --ping` |
| `sa version` | Show version | `sa version` |

### Common Options

| Option | Short | Applies To | Description |
|:-------|:------|:-----------|:------------|
| `--format` | `-f` | `pdf`, `video`, `web`, `text`, `audio`, `repo`, `auto`, `export`, `import-skill` | `study`, `skill`, `web`, `anki`, or `all` |
| `--title` | `-t` | `pdf`, `video`, `web`, `text`, `repo`, `auto`, `import-skill` | Custom title for the generated pack |
| `--output` | `-o` | `pdf`, `video`, `web`, `text`, `audio`, `repo`, `auto`, `export`, `import-skill` | Output directory (default: `./output`) |
| `--count` | `-n` | `quiz`, `review` | Number of questions / flashcards |
| `--difficulty` | `-d` | `quiz` | Filter by difficulty: `easy`, `medium`, `hard` |
| `--no-shuffle` | — | `quiz`, `review` | Keep original order instead of randomizing |
| `--json` | `-j` | `info`, `audit` | Output as JSON |
| `--strict` | — | `audit` | Fail if any learning item lacks source evidence |
| `--lang` | `-l` | `pdf`, `video`, `web`, `text`, `audio`, `repo`, `auto` | Output language (e.g. `auto`, `en`, `zh`, `ja`, `es`). Keeps verbatim source quotes in the original language |
| `--concurrency` | `-c` | `pdf`, `video`, `web`, `text`, `audio`, `repo`, `auto` | Parallel LLM calls for per-section map (default 6) |
| `--no-cache` | — | `pdf`, `video`, `web`, `text`, `audio`, `repo`, `auto` | Bypass the on-disk LLM call cache |
| `--no-zip` | — | `share` | Skip the ready-to-send ZIP (included by default) |

---

## Python API

```python
from skill_anything import Engine

engine = Engine()

# Generate from any source
pack = engine.from_pdf("textbook.pdf", title="ML Fundamentals")
pack = engine.from_video("https://youtube.com/watch?v=xxx")
pack = engine.from_web("https://example.com/article")
pack = engine.from_text("notes.md")
pack = engine.from_repo(".")
pack = engine.from_skill("./output/my-skill")
pack = engine.from_source("auto-detect.pdf")  # auto-detect

# Write to disk (creates .yaml + .md and an optional concept-map image)
engine.write(pack, "./output")

# Portable v0.4 outputs
engine.write_web(pack, "./output")   # self-contained <slug>-site/index.html
engine.write_anki(pack, "./output")  # Anki-compatible TSV
engine.write(pack, "./output", format="all")

# Load an existing pack
pack = Engine.load("output/my-skill.yaml")

# Inspect the contents
print(f"Title:      {pack.title}")
print(f"Source:     {pack.source_type.value} — {pack.source_ref}")
print(f"Concepts:   {len(pack.key_concepts)}")
print(f"Glossary:   {len(pack.glossary)} terms")
print(f"Quiz:       {len(pack.quiz_questions)} questions")
print(f"Flashcards: {len(pack.flashcards)} cards")
print(f"Exercises:  {len(pack.practice_exercises)} tasks")

# Access individual components
for q in pack.quiz_questions[:3]:
    print(f"[{q.question_type.value}] {q.question}")

for card in pack.flashcards[:3]:
    print(f"Q: {card.front}")
    print(f"A: {card.back}\n")

# Export to dict / JSON
import json
data = pack.to_dict()
print(json.dumps(data, indent=2, ensure_ascii=False))
```

---

## Environment Variables

All configuration is done through environment variables (set in `.env` or your shell):

| Variable | Description | Default |
|:---------|:------------|:--------|
| `SKILL_ANYTHING_API_KEY` | LLM API key. Falls back to `OPENAI_API_KEY` | — |
| `SKILL_ANYTHING_API_BASE` | Chat completions base URL. Falls back to `OPENAI_API_BASE` | — |
| `SKILL_ANYTHING_MODEL` | Chat model name | `gpt-4o` |
| `SKILL_ANYTHING_MODEL_FAST` | (v0.3) Fast/cheap tier for per-section map calls. Falls back to `SKILL_ANYTHING_MODEL` | — |
| `SKILL_ANYTHING_MODEL_SMART` | (v0.3) Stronger tier for global reduce call. Falls back to `SKILL_ANYTHING_MODEL` | — |
| `SKILL_ANYTHING_CONCURRENCY` | Concurrent per-section LLM calls | `6` |
| `SKILL_ANYTHING_LANG` | Default output language (`auto`, `en`, `zh`, `ja`, `es`, ...) | `auto` |
| `SKILL_ANYTHING_IMAGE_API_BASE` | Image generation base URL. Falls back to `SKILL_ANYTHING_API_BASE` | — |
| `SKILL_ANYTHING_IMAGE_MODEL` | Image model name | `dall-e-3` |
| `SKILL_ANYTHING_PROXY` | HTTP proxy for API requests. Falls back to `HTTPS_PROXY` / `HTTP_PROXY` | — |
| `SKILL_ANYTHING_WHISPER_MODEL` | Whisper API model name for audio transcription | `whisper-1` |

The `.env` file is loaded automatically from the current working directory or the project root. Example:

```bash
SKILL_ANYTHING_API_KEY=sk-your-api-key-here
SKILL_ANYTHING_API_BASE=https://api.openai.com/v1
SKILL_ANYTHING_MODEL=gpt-4o
# SKILL_ANYTHING_MODEL_FAST=gpt-4o-mini
# SKILL_ANYTHING_MODEL_SMART=gpt-4o
# SKILL_ANYTHING_CONCURRENCY=6
SKILL_ANYTHING_IMAGE_API_BASE=https://api.openai.com/v1
SKILL_ANYTHING_IMAGE_MODEL=dall-e-3
# SKILL_ANYTHING_PROXY=http://127.0.0.1:7890
```

---

## Project Structure

```
Skill-Anything/
├── skill_anything/
│   ├── __init__.py
│   ├── cli.py                  # Typer CLI entry point (sa / skill-anything)
│   ├── engine.py               # Core orchestration: Parser → Generators → SkillPack
│   ├── grounding.py            # Verbatim quote verification, ordered prompt windows, CJK splitting
│   ├── validation.py           # Deterministic pack audit (sa audit --strict)
│   ├── linting.py              # Agent Skills / Agensi compliance linter (sa lint)
│   ├── llm.py                  # OpenAI-compatible API client (chat + image)
│   ├── models.py               # Data models: KnowledgeChunk, SkillPack, SourceCitation, ...
│   ├── parsers/
│   │   ├── base.py             # Abstract base parser
│   │   ├── pdf_parser.py       # PDF extraction (pdfplumber / pymupdf / pypdf)
│   │   ├── video_parser.py     # YouTube transcript / subtitle parsing
│   │   ├── web_parser.py       # Webpage scraping (httpx + BeautifulSoup)
│   │   ├── text_parser.py      # Plain text / Markdown reading
│   │   └── audio_parser.py     # Audio transcription (Whisper local / API)
│   ├── generators/
│   │   ├── knowledge_gen.py    # Summary, notes, glossary, cheat sheet, learning path
│   │   ├── quiz_gen.py         # 6 quiz question types
│   │   ├── flashcard_gen.py    # Spaced-repetition flashcards
│   │   ├── practice_gen.py     # Hands-on exercises
│   │   └── visual_gen.py       # AI-generated concept map images
│   ├── exporters/
│   │   ├── __init__.py         # Exporter registry
│   │   ├── skill_exporter.py   # SKILL.md export (Claude Code / Cursor / Codex)
│   │   └── portable_exporter.py # Offline web site + Anki TSV exports
│   └── interactive/
│       ├── quiz_runner.py      # CLI interactive quiz with grading
│       └── review_runner.py    # CLI flashcard review with multi-round repetition
├── skills/
│   └── skill-anything/         # Skill-Anything packaged as an Agent Skill (Agensi / Claude / Codex / Cursor)
│       ├── SKILL.md
│       ├── references/         # Schema, Agensi tools guide, output templates
│       └── scripts/            # extract_source.py, validate_pack.py, render_outputs.py, study_session.py (SM-2)
├── tests/
│   ├── conftest.py
│   └── test_*.py
├── assets/
├── pyproject.toml              # Package config, dependencies, scripts
├── requirements.txt
├── .env.example                # Environment variable template
└── LICENSE
```

---

## Use Cases

| Category | Use Case | Recommended Source |
|:---------|:---------|:-------------------|
| **Self-Study** | Turn any textbook, paper, or tutorial into an interactive study pack | PDF, Text |
| **Video Learning** | Convert YouTube lectures, conference talks, or courses into quizzable notes | Video URL |
| **Research & Reading** | Extract structured knowledge from blog posts, documentation, or articles | Webpage |
| **Team Training** | Generate onboarding quizzes and review materials from internal docs | PDF, Text |
| **Repo Onboarding** | Turn a codebase into notes, glossary, quiz, and learning path for new contributors | Repo |
| **Exam Prep** | Auto-generate practice tests from study materials | PDF, Text |
| **Content Repurposing** | Turn long-form content into flashcards, cheat sheets, and exercises | Any |
| **Teaching** | Create assessment materials from lesson plans or lecture notes | Text, PDF |
| **Agent Knowledge** | Produce structured YAML for AI agents, scripts, and downstream tools to query | Any |
| **AI Skill Creation** | Export the generated pack as SKILL.md for Claude Code, Cursor, or Codex | Any |

---

## FAQ

<details><summary><b>Does it work without an LLM API key?</b></summary>

Yes. Without an API key, Skill-Anything falls back to **rule-based generation**. All features work (quiz, flashcards, notes, etc.) but the quality is lower compared to LLM-powered generation. The concept map image requires an image generation API and will be skipped when unavailable.

</details>

<details><summary><b>How can a PDF or video become a "skill"?</b></summary>

Strictly speaking, the raw PDF or video does **not** become a skill by itself.

The pipeline is:

1. Extract content from the source
2. Turn it into a structured study pack (`.yaml`, `.md`, quizzes, flashcards, exercises)
3. Optionally export that pack as a `SKILL.md` directory for AI tools

So the default output is better thought of as a **study pack** or **knowledge pack**. The `skill` format is an **optional export target** for agent ecosystems.

</details>

<details><summary><b>What changed in v0.2?</b></summary>

v0.2 adds a lightweight skill toolchain on top of the existing study-pack workflow:

- `sa repo` for local and public GitHub repositories
- `sa import-skill` for importing existing `SKILL.md` packages back into YAML/study format
- `sa lint` for validating skill packages before sharing or re-exporting them

</details>

<details><summary><b>What changed in v0.3?</b></summary>

v0.3 makes Skill-Anything work on **long sources** — books, multi-hour talks, large repos:

- Section-aware parsing (PDF outline, heading-split text/web, time-bucketed video/audio)
- Map-reduce knowledge generation — per-section map + global reduce, no more 15K-char truncation
- Per-section quota for quiz / flashcards / exercises — every chapter gets coverage
- Concurrent LLM execution (`--concurrency`) with a disk cache (`./output/.skill-anything/`)
- Two-tier model routing via `SKILL_ANYTHING_MODEL_FAST` / `SKILL_ANYTHING_MODEL_SMART`
- Bypass the cache with `--no-cache` for clean runs

See [`RELEASE_NOTES_v0.3.md`](RELEASE_NOTES_v0.3.md) for details and a case study.

</details>

<details><summary><b>Which format should I use: `study`, `skill`, or `all`?</b></summary>

Use `study` if the main user is a human learner and you want notes, quiz/review commands, and a readable study guide.

Use `skill` if the main user is an AI tool such as Claude Code, Cursor, or Codex and you want a `SKILL.md` directory.

Use `all` if you want one run to serve both people and AI tools.

</details>

<details><summary><b>Which LLM providers are supported?</b></summary>

Any provider that exposes an **OpenAI-compatible** chat completions endpoint. This includes OpenAI, DeepSeek, Qwen (Dashscope), Ollama, vLLM, LiteLLM, and many others. Just set `SKILL_ANYTHING_API_BASE` to the provider's base URL.

</details>

<details><summary><b>Can I use a local LLM?</b></summary>

Yes. Run a local model with [Ollama](https://ollama.com/), [vLLM](https://github.com/vllm-project/vllm), or any OpenAI-compatible server, then point `SKILL_ANYTHING_API_BASE` to it (e.g. `http://localhost:11434/v1` for Ollama). Set `SKILL_ANYTHING_API_KEY` to any non-empty string (e.g. `dummy`).

</details>

<details><summary><b>How do I process local video files?</b></summary>

Skill-Anything needs a subtitle file for video content. Place a `.srt` or `.vtt` file alongside your video file (same name, different extension), then run `sa video your-video.mp4`. To generate subtitles from audio, use [OpenAI Whisper](https://github.com/openai/whisper):

```bash
whisper your-video.mp4 --output_format srt
sa video your-video.srt
```

</details>

<details><summary><b>What PDF libraries does it use?</b></summary>

The PDF parser tries backends in priority order: `pdfplumber` (best quality) → `pymupdf` (fitz) → `pypdf`. Install at least one. `pdfplumber` is included with `pip install skill-anything[pdf]` or `[all]`.

</details>

<details><summary><b>Can I customize the number of quiz questions or flashcards?</b></summary>

At generation time, the number is determined automatically based on content length. At quiz/review time, use `--count` / `-n` to limit the number of questions or cards presented:

```bash
sa quiz output/pack.yaml -n 10 -d hard     # 10 hard questions
sa review output/pack.yaml -n 20           # 20 flashcards
```

</details>

<details><summary><b>What is the output YAML used for?</b></summary>

The `.yaml` file is the structured data store that powers all interactive commands (`sa quiz`, `sa review`, `sa info`). You can also load it programmatically via `Engine.load()` and integrate it into your own tools, pipelines, or AI agent systems.

</details>

---

## Contributing

Contributions are welcome. To set up the development environment:

**PR must pass pytest & ruff checks**

```bash
git clone https://github.com/SYuan03/Skill-Anything.git
cd Skill-Anything
pip install -e ".[all,dev]"
```

Run tests:

```bash
pytest
```

Run linting:

```bash
ruff check .
```

---

<p align="center">
  <a href="LICENSE">MIT License</a> — free to use, modify, and distribute.
</p>

<p align="center">
  <b>Skill-Anything</b> — <i>Turn source material into reusable learning systems.</i>
</p>
