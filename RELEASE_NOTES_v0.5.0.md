# Skill-Anything v0.5.0 — First-Class DeepSeek, Academic PDF Intelligence & Offline SVG Concept Map

v0.5.0 upgrades Skill-Anything for real-world academic papers, high-throughput OpenAI-compatible gateways (DeepSeek V3/R1/V4, Qwen, Kimi, OpenRouter, Ollama, vLLM), and zero-dependency shareable learning sites.

## First-Class DeepSeek & Reasoning Model Support

- **Zero-config provider auto-detection**: Setting `DEEPSEEK_API_KEY`, `DASHSCOPE_API_KEY`, `MOONSHOT_API_KEY`, or `OPENROUTER_API_KEY` automatically resolves the right API base URL and default chat model (e.g. `deepseek-chat`).
- **Two-tier routing & reasoning models**: Run fast parallel section map calls on `deepseek-chat` and global synthesis on `deepseek-reasoner` (`SKILL_ANYTHING_MODEL_FAST` / `SKILL_ANYTHING_MODEL_SMART`). Reasoning models (`deepseek-reasoner`, `r1`, `qwq`, `o1`/`o3`/`o4`) automatically omit custom `temperature`, reserve `>= 8192` token headroom, strip `<think>...</think>`, and report `reasoning_tokens` + `cached_tokens` (`prompt_cache_hit_tokens`).
- **Hybrid thinking & high-load resilience**: Tested live against DeepSeek V4.1 on vLLM—automatically expands `max_tokens` once if chain-of-thought exhausts a budget, supports `SKILL_ANYTHING_DISABLE_THINKING=1` (`chat_template_kwargs.enable_thinking=false`), retries transient `503 overflow` / `429 Retry-After` / connection resets (`SKILL_ANYTHING_MAX_RETRIES`, `SKILL_ANYTHING_TIMEOUT`), and honors `NO_PROXY` natively for local/intranet endpoints.
- **Native JSON mode + LaTeX-tolerant repair**: Enables `response_format={"type": "json_object"}` with automatic 400 fallback caching, repairs unescaped LaTeX backslashes (`\sqrt`, `\frac`, `\alpha`) and trailing commas, and structures static prompt instructions up front to maximize DeepSeek Context Caching.
- **Diagnostics (`sa doctor [--ping] [--json]`)**: Inspect active provider, fast/smart models, reasoning detection, JSON mode, concept map mode, proxy bypass, and optional parser dependencies in one command.

## Academic PDF & Output Quality Upgrades

- **Automatic bibliography stripping & true page numbers**: `PDFParser` now detects unbookmarked academic `References` / `Bibliography` / `参考文献` backmatter tails (saving 30%+ tokens and preventing citation-list quiz noise) and maps every chunk to its true source page past chunk overlap.
- **Localized LLM Outline summaries**: `Outline` tables now synthesize from per-section LLM summaries in the requested `--lang` instead of raw PDF headers or figure captions.
- **Balanced MCQ / scenario options**: Eliminates LLM "Option A" position bias via balanced prompt constraints and safe deterministic option redistribution (skipping questions whose explanations reference option letters).
- **Multilingual near-duplicate filtering & typography-aware grounding**: Deduplicates overlapping CJK/English exercise titles and flashcards across split windows while matching PDF curly quotes, dashes, and inline Markdown markers strictly without weakening hallucination checks.

## Offline Interactive Site v2 & Live Agent Skill

- **Clickable offline SVG Concept Map**: `WebExporter` (`--format web` / `sa share`) now renders a theme-aware, 100% offline vector SVG concept map right inside Overview—click any concept node to jump directly to its explanation. Includes native CJK typography (`PingFang SC`, `Microsoft YaHei`, `Noto Sans CJK SC`).
- **Automatic Mermaid concept maps**: Text-only APIs (such as DeepSeek, Moonshot, Groq, or Ollama) skip `/images/generations` calls and embed a clean `flowchart TD` Mermaid diagram in the Markdown study guide.
- **Live on Agensi Marketplace**: Install or run Skill-Anything directly inside your AI agent with zero personal API keys at [agensi.io/skills/skill-anything-any-source-to-verified-study-pack-site](https://www.agensi.io/skills/skill-anything-any-source-to-verified-study-pack-site).

## Verification

- `ruff check .` — 0 warnings / 0 errors
- `pytest -q` — 126 passed (full env) and 125 passed, 1 skipped (no-extras CI simulation)
- `python scripts/quality_smoke.py` — 4/4 cases passed with 100% citation coverage
- End-to-end live verified on a real arXiv technical report (`--lang zh --format all`) with 100% verbatim quote coverage (`sa audit --strict` & `sa lint` passing)
