# Agensi Hosted Tools Integration Guide

When this skill runs inside an agent connected to **Agensi** (`agensi.io` MCP), it can leverage Agensi's hosted tools without asking the user to create external accounts or configure API keys.

## Core Principles

1. **Always discover tools dynamically**: Never hardcode guessed tool schemas. Call `find_tools` first to inspect available tool IDs, input parameters, and per-call pricing.
2. **Cost transparency before execution**: Before invoking any paid Agensi tool, briefly tell the user which tool(s) you plan to call and the estimated number of calls/cost, and proceed once approved.
3. **Graceful fallback outside Agensi**: If `find_tools` is unavailable or the user declines paid tool calls, fall back seamlessly to local extraction, Mermaid diagrams, and text-only outputs.

---

## 1. Live Research & Source Extraction (Perplexity & Exa)

Use these when:
- The user provides a **bare topic** instead of a file (e.g., *"Create a study pack on speculative decoding"*).
- The user provides a **URL** whose HTML is JS-rendered or paywall-free but noisy.
- The user wants **up-to-date citations and learning-path resources** added to a local source.

### Discovery & Steps
1. Call `find_tools` with queries `"exa"` and `"perplexity"` to retrieve exact tool IDs and schemas.
2. **Topic discovery**:
   - Call the **Perplexity** search/answer tool to get a cited high-level overview and identify the 4–8 core subtopics (which become your study-pack sections).
   - Call **Exa** search / contents tools to fetch authoritative primary sources (papers, official docs, canonical guides) for each subtopic.
3. **URL extraction**:
   - Use **Exa** contents/extract tool on the user's URL to obtain clean Markdown text, then split by headings into sections.
4. Preserve all cited source URLs in `metadata.sources` and in the `## Learning Path -> Recommended Resources` section.

### Fallback (No Agensi MCP)
- Use the host agent's native web search/fetch tool if available, or ask the user to supply local files / pasted text.

---

## 2. Visual Concept Map Generation (Flux)

Use this to generate a crisp, printable visual concept map diagram (`<slug>-concept-map.png`) showing how the pack's core concepts connect.

### Discovery & Steps
1. Call `find_tools` with query `"flux"` to locate the active FLUX image generation tool (e.g., FLUX Schnell for fast drafts or FLUX Pro/Dev for highest text fidelity) and check its input schema and per-image cost.
2. Construct a focused, minimal prompt from the top 6–8 key concepts:
   > "A clean, minimal architectural concept map diagram for '<Title>'. White background, rounded rectangular nodes connected by directional arrows showing relationships between: <Concept 1>, <Concept 2>, ..., <Concept N>. Consistent blue, teal, and slate color palette, clear high-contrast labels, generous whitespace, purely informational, no decorative clutter."
3. Save or download the rendered image to `<output-dir>/<slug>-concept-map.png` (and copy to `<output-dir>/<slug>/assets/concept-map.png` when exporting a child skill).
4. Reference it in `## Concept Map` of `<slug>.md` as `![Concept Map](<slug>-concept-map.png)`.

### Fallback (No Agensi MCP or User Prefers Free)
- Generate a clean `mermaid` `flowchart TD` (or `flowchart LR`) diagram directly inside `## Concept Map` in `<slug>.md`. Quote node labels containing parentheses or punctuation to keep Mermaid syntax valid.

---

## 3. Audio Transcription & Spoken Study Briefings (ElevenLabs)

ElevenLabs unlocks **two** high-value audio workflows:

### Workflow A — Audio Lecture / Podcast to Study Pack (Speech-to-Text)
1. When the user supplies an audio file (`.mp3`, `.wav`, `.m4a`, `.flac`, `.ogg`), call `find_tools` with query `"elevenlabs"` to locate ElevenLabs speech-to-text (`Scribe`).
2. Transcribe the audio with timestamps, bucket segments into ~5-minute sections, and feed them into the standard map-reduce study-pack pipeline.
3. **Fallback**: Use local `sa audio <file>` (if `skill-anything[audio]` is installed) or ask the user for a `.srt`/`.vtt` transcript.

### Workflow B — Spoken Study Briefing / Commute Podcast (Text-to-Speech)
1. After generating the study pack, offer to produce a 2–4 minute narrated study briefing (or spoken Q&A flashcard drill) for hands-free listening.
2. Call `find_tools` with query `"elevenlabs"` to locate text-to-speech (`eleven_v4` or voice synthesis) and check character-based cost.
3. Draft a conversational, clear narration script (~300–500 words — roughly 2–3 minutes of audio, keeping cost low and pacing natural):
   - 30s: Core thesis & why it matters
   - 90s: Top 5 key concepts explained with concrete intuition
   - 45s: Common pitfalls & top actionable takeaways
4. Save the audio file as `<output-dir>/<slug>-briefing.mp3` and save the script as `<output-dir>/<slug>-briefing.txt`.
5. **Fallback**: Save the narration script as `<output-dir>/<slug>-briefing.md` so the user can read it or play it with any local TTS tool.
