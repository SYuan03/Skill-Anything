"""Resilient JSON extraction for LLM outputs across OpenAI, DeepSeek, Qwen, and R1 models.

Handles common real-world quirks from OpenAI-compatible APIs without relaxing
schema or grounding verification:
- ``<think>...</think>`` chain-of-thought prefixes from DeepSeek-R1 / QwQ
- Markdown ```json ... ``` fences
- Unescaped LaTeX backslashes inside JSON strings (e.g. ``\\sqrt``, ``\\frac``, ``\\alpha``)
- Trailing commas before ``}`` or ``]``
- Both bare JSON arrays (``[...]``) and JSON-mode object wrappers (``{"questions": [...]}``)
"""

from __future__ import annotations

import json
import re
from typing import Any

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_FENCE_START_RE = re.compile(r"^```[a-zA-Z0-9_-]*\s*\n?")
_FENCE_END_RE = re.compile(r"\n?```\s*$")
_TRAILING_COMMA_RE = re.compile(r",\s*([}\]])")
# Escape single backslashes that do not start a valid JSON escape sequence.
_INVALID_ESCAPE_RE = re.compile(r'(?<!\\)\\(?!["\\/bfnrt]|u[0-9a-fA-F]{4})')


def strip_thinking_and_fences(raw: str) -> str:
    """Remove reasoning tags and outer Markdown code fences from LLM text."""
    text = _THINK_RE.sub("", str(raw or ""))
    if "</think>" in text.lower():
        text = re.split(r"</think>", text, flags=re.IGNORECASE)[-1]
    text = text.strip()
    if text.startswith("```"):
        text = _FENCE_START_RE.sub("", text)
        text = _FENCE_END_RE.sub("", text)
    return text.strip()


def _repair_json_text(text: str) -> str:
    """Repair common non-strict JSON artifacts (LaTeX escapes, trailing commas)."""
    fixed = _INVALID_ESCAPE_RE.sub(r"\\\\", text)
    fixed = _TRAILING_COMMA_RE.sub(r"\1", fixed)
    return fixed


def _loads_tolerant(text: str) -> Any | None:
    for candidate in (text, _repair_json_text(text)):
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue
    return None


def parse_llm_json_object(raw: str) -> dict[str, Any] | None:
    """Parse a JSON object from raw LLM output, returning ``None`` on failure."""
    text = strip_thinking_and_fences(raw)
    if not text:
        return None
    data = _loads_tolerant(text)
    if isinstance(data, dict):
        return data
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        data = _loads_tolerant(match.group())
        if isinstance(data, dict):
            return data
    return None


def parse_llm_json_list(
    raw: str,
    *,
    wrapper_keys: tuple[str, ...] = ("items",),
    required_key: str | None = None,
) -> list[dict[str, Any]] | None:
    """Parse a list of dicts from raw LLM output, returning ``None`` on failure.

    Accepts both bare JSON arrays (``[...]``) and JSON-mode object wrappers
    (``{"questions": [...]}``). Returns ``None`` when the response cannot be
    parsed so callers can retry instead of caching empty failures.
    """
    text = strip_thinking_and_fences(raw)
    if not text:
        return None

    def _extract_list(obj: Any) -> list[dict[str, Any]] | None:
        if isinstance(obj, list):
            items = [x for x in obj if isinstance(x, dict)]
            if required_key is not None:
                items = [x for x in items if required_key in x]
            return items
        if isinstance(obj, dict):
            for key in (*wrapper_keys, "items", "data", "results"):
                val = obj.get(key)
                if isinstance(val, list):
                    return _extract_list(val)
            list_values = [v for v in obj.values() if isinstance(v, list)]
            if len(list_values) == 1:
                return _extract_list(list_values[0])
        return None

    data = _loads_tolerant(text)
    if data is not None:
        extracted = _extract_list(data)
        if extracted is not None:
            return extracted

    # Fall back to outermost [...] or {...} extraction when prose surrounds JSON.
    for pattern in (r"\[.*\]", r"\{.*\}"):
        match = re.search(pattern, text, re.DOTALL)
        if match:
            data = _loads_tolerant(match.group())
            if data is not None:
                extracted = _extract_list(data)
                if extracted is not None:
                    return extracted
    return None
