# Agensi Hosted Tools Integration Guide

When this skill runs on **Agensi** (`agensi.io`), up to 10 hosted tools from `agensi.io/tools` can be attached to the skill on the marketplace (e.g., Perplexity, Exa, Flux, ElevenLabs). Users never need their own third-party API accounts—they approve the per-call tool cost directly through their Agensi balance.

## Core Principles

1. **Discover available tools dynamically**: Never assume a fixed tool ID. Inspect the tools attached to your current session (or call `find_tools` if exposed by your MCP runtime) to check exact tool names, input schemas, and per-call pricing.
2. **Confirm paid calls upfront**: Before invoking paid hosted tools, briefly tell the user which tool(s) you plan to call and roughly how many calls are needed, then proceed once approved.
3. **Always degrade gracefully**: If a specific tool is unavailable or the user prefers a zero-cost run, automatically fall back to local extraction, Mermaid diagrams, and text-only briefings without failing the workflow.

---

## 1. Live Research & Clean Web Extraction (Perplexity & Exa)

Use these when:
- The user provides a **bare topic** instead of local files (e.g., *"Build a study pack on FlashAttention-3"*).
- The user gives a **URL** that needs clean Markdown extraction.
- The user wants **up-to-date citations and recommended reading** added to their learning path.

### Workflow
1. Check available search/extraction tools in your session (e.g., Perplexity answer/search, Exa neural search / page contents).
2. **Topic-to-Study-Pack**:
   - Run a cited overview search (Perplexity) to map 4–8 core subtopics.
   - Fetch primary sources (Exa search + contents) for those subtopics.
   - Save the gathered sections into `<work-dir>/sections.json` with source URLs as locators so `scripts/validate_pack.py --source-sections <work-dir>/sections.json --strict` verifies every quiz/flashcard quote verbatim.
3. Include verified source URLs in `learning_path.resources` and `metadata.sources`.

### Fallback (No Hosted Search Tools)
- Use your agent's built-in web reader/search, or ask the user to supply local files / pasted text.

---

## 2. Visual Concept Map Diagrams (Flux)

Use a connected image-generation model (e.g., Flux Schnell / Dev / Pro on Agensi) to create a clean visual concept map saved as `<output-dir>/<slug>-concept-map.png`.

### Prompt Pattern
> "A clean, minimal architectural concept map diagram for '<Title>'. Pure white background, rounded rectangular nodes connected by clear directional arrows showing how these core concepts relate: <Concept 1>, <Concept 2>, ..., <Concept N>. Cohesive indigo, teal, and slate palette, crisp legible labels, generous whitespace, purely informational with zero decorative clutter."

Pass the resulting PNG to `scripts/render_outputs.py ... --concept-map "<path>"` so it is wired into both the Markdown study guide and exported child skill.

### Fallback (No Image Tool)
- Embed a valid `mermaid` `flowchart TD` diagram inside `detailed_notes` / `cheat_sheet` (quote node labels containing parentheses or special characters).

---

## 3. Audio Transcription & Spoken Study Briefings (ElevenLabs)

### Workflow A — Lecture / Podcast Audio to Study Pack (Speech-to-Text)
1. When the user supplies an audio file (`.mp3`, `.wav`, `.m4a`, `.flac`, `.ogg`), use an attached speech-to-text tool (e.g., ElevenLabs Scribe) to transcribe with timestamps.
2. Bucket segments into ~5-minute sections, save `<work-dir>/sections.json`, and run the grounded study-pack pipeline.
3. **Fallback**: If the open-source `skill-anything` CLI (`sa audio`) or local Whisper is installed, use it; otherwise ask for a `.srt`/`.vtt` transcript.

### Workflow B — Spoken Study Briefing / Commute Podcast (Text-to-Speech)
1. After rendering the study pack, offer a 2–3 minute narrated study briefing for hands-free review.
2. Draft a tight, conversational script (~300–450 words, keeping character cost low):
   - **30s**: Core thesis and why it matters
   - **90s**: Top 5 concepts with crisp mental models
   - **45s**: Common pitfalls and key takeaways
3. Render via an attached TTS tool (e.g., ElevenLabs voice synthesis) to `<output-dir>/<slug>-briefing.mp3` and save the text script to `<output-dir>/<slug>-briefing.txt`.
4. **Fallback**: Save the narration script as `<output-dir>/<slug>-briefing.md`.
