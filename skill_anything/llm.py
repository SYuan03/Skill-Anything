# -*- coding: utf-8 -*-
"""Shared LLM client — loads config from .env, supports chat and image generation.

Built for zero-friction compatibility across OpenAI, DeepSeek (deepseek-chat &
deepseek-reasoner / R1), Qwen (DashScope), Moonshot/Kimi, OpenRouter, Ollama,
vLLM, and any OpenAI-compatible gateway.
"""

from __future__ import annotations

import base64
import logging
import os
import random
import re
import threading
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from urllib.request import proxy_bypass

log = logging.getLogger(__name__)

_env_loaded = False
_state_lock = threading.Lock()
_CLIENT_CACHE: dict[tuple[str, str, str], Any] = {}
_JSON_MODE_UNSUPPORTED: set[tuple[str, str]] = set()
_EXTRA_BODY_UNSUPPORTED: set[tuple[str, str]] = set()
_IMAGE_API_UNSUPPORTED: set[str] = set()
_USAGE: dict[str, int] = {
    "calls": 0,
    "prompt_tokens": 0,
    "completion_tokens": 0,
    "cached_tokens": 0,
    "reasoning_tokens": 0,
}

# Known text-only API hosts that do not expose /images/generations.
_TEXT_ONLY_IMAGE_HOSTS = (
    "api.deepseek.com",
    "api.moonshot.cn",
    "api.groq.com",
    "api.anthropic.com",
    "generativelanguage.googleapis.com",
)

# Default (base_url, model) hints by API host substring.
_HOST_DEFAULT_MODELS: tuple[tuple[str, str], ...] = (
    ("deepseek.com", "deepseek-chat"),
    ("dashscope.aliyuncs.com", "qwen-plus"),
    ("moonshot.cn", "moonshot-v1-8k"),
    ("bigmodel.cn", "glm-4-flash"),
    ("openrouter.ai", "deepseek/deepseek-chat"),
    ("localhost:11434", "llama3"),
    ("127.0.0.1:11434", "llama3"),
)

# Native provider API key fallbacks when SKILL_ANYTHING_API_KEY / OPENAI_API_KEY are unset.
_PROVIDER_FALLBACKS: tuple[tuple[str, str, str, str], ...] = (
    ("DEEPSEEK_API_KEY", "deepseek", "https://api.deepseek.com/v1", "deepseek-chat"),
    (
        "DASHSCOPE_API_KEY",
        "dashscope",
        "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "qwen-plus",
    ),
    ("MOONSHOT_API_KEY", "moonshot", "https://api.moonshot.cn/v1", "moonshot-v1-8k"),
    ("OPENROUTER_API_KEY", "openrouter", "https://openrouter.ai/api/v1", "deepseek/deepseek-chat"),
)

_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


def is_reasoning_model(model: str) -> bool:
    """Return whether ``model`` is a chain-of-thought reasoning model."""
    normalized = (model or "").strip().lower()
    # Handle provider-prefixed IDs like "deepseek/deepseek-r1" or "openai/o3-mini".
    short = normalized.rsplit("/", 1)[-1]
    if short.startswith(("gpt-5", "gpt-6", "o1", "o3", "o4", "qwq")):
        return True
    if "reasoner" in short or "thinking" in short:
        return True
    return bool(re.search(r"(?:^|[-_])r1(?:$|[-_.])", short))


def _allows_custom_temperature(model: str) -> bool:
    """Return whether a model family accepts non-default temperature values."""
    return not is_reasoning_model(model)


def _strip_thinking_tags(text: str) -> str:
    """Remove ``<think>...</think>`` blocks emitted by R1/QwQ gateways."""
    cleaned = _THINK_BLOCK_RE.sub("", text)
    if "</think>" in cleaned.lower():
        # Handle responses where an opening <think> tag was omitted.
        cleaned = re.split(r"</think>", cleaned, flags=re.IGNORECASE)[-1]
    return cleaned.strip()


def _infer_provider(api_base: str | None, fallback_name: str = "") -> str:
    if fallback_name:
        return fallback_name
    base = (api_base or "").lower()
    if not base or "api.openai.com" in base:
        return "openai"
    if "deepseek.com" in base:
        return "deepseek"
    if "dashscope.aliyuncs.com" in base:
        return "dashscope"
    if "moonshot.cn" in base:
        return "moonshot"
    if "bigmodel.cn" in base:
        return "zhipu"
    if "openrouter.ai" in base:
        return "openrouter"
    if "11434" in base or "ollama" in base:
        return "ollama"
    return "custom"


def _infer_model_for_base(api_base: str | None) -> str:
    base = (api_base or "").lower()
    for host_hint, model_name in _HOST_DEFAULT_MODELS:
        if host_hint in base:
            return model_name
    return "gpt-4o"


def _ensure_env() -> None:
    global _env_loaded
    if _env_loaded:
        return
    _env_loaded = True
    try:
        from dotenv import load_dotenv

        for candidate in [Path.cwd() / ".env", Path(__file__).resolve().parent.parent / ".env"]:
            if candidate.exists():
                load_dotenv(candidate, override=False)
                return
    except ImportError:
        pass


def resolve_config() -> dict[str, Any]:
    """Resolve effective LLM configuration from environment variables."""
    _ensure_env()

    api_key = os.getenv("SKILL_ANYTHING_API_KEY") or os.getenv("OPENAI_API_KEY", "")
    api_base = os.getenv("SKILL_ANYTHING_API_BASE") or os.getenv("OPENAI_API_BASE") or ""
    provider_hint = ""
    fallback_model = ""
    key_source = ""

    if os.getenv("SKILL_ANYTHING_API_KEY"):
        key_source = "SKILL_ANYTHING_API_KEY"
    elif os.getenv("OPENAI_API_KEY"):
        key_source = "OPENAI_API_KEY"
    else:
        for env_var, prov_name, default_base, default_mod in _PROVIDER_FALLBACKS:
            val = os.getenv(env_var, "")
            if val:
                api_key = val
                key_source = env_var
                provider_hint = prov_name
                if not api_base:
                    api_base = default_base
                fallback_model = default_mod
                break

    model = (
        os.getenv("SKILL_ANYTHING_MODEL")
        or fallback_model
        or _infer_model_for_base(api_base)
    )
    fast_model = (
        os.getenv("SKILL_ANYTHING_MODEL_FAST")
        or os.getenv("SKILL_ANYTHING_FAST_MODEL")
        or model
    )
    smart_model = (
        os.getenv("SKILL_ANYTHING_MODEL_SMART")
        or os.getenv("SKILL_ANYTHING_SMART_MODEL")
        or model
    )
    explicit_proxy = os.getenv("SKILL_ANYTHING_PROXY") or ""
    env_proxy = os.getenv("HTTPS_PROXY") or os.getenv("HTTP_PROXY") or ""
    effective_host = (urlparse(api_base or "https://api.openai.com/v1").hostname or "").lower()
    if explicit_proxy:
        proxy = explicit_proxy
    elif env_proxy and effective_host and not _host_bypasses_proxy(effective_host):
        proxy = env_proxy
    else:
        proxy = ""
    provider = _infer_provider(api_base, provider_hint) if api_key else "offline"

    return {
        "available": bool(api_key),
        "provider": provider,
        "key_source": key_source,
        "api_key": api_key,
        "api_base": api_base,
        "model": model,
        "fast_model": fast_model,
        "smart_model": smart_model,
        "proxy": proxy,
        "explicit_proxy": explicit_proxy,
        "disable_thinking": _disable_thinking_requested(),
        "max_retries": _max_retries(),
        "image_api_base": os.getenv("SKILL_ANYTHING_IMAGE_API_BASE") or "",
        "image_model": os.getenv("SKILL_ANYTHING_IMAGE_MODEL", "dall-e-3"),
        "image_available": image_generation_available(
            api_key=api_key,
            api_base=api_base,
            image_api_base=os.getenv("SKILL_ANYTHING_IMAGE_API_BASE") or "",
        ),
    }


def default_model() -> str:
    """Return the resolved default chat model for the current environment."""
    return str(resolve_config()["model"])


def reset_usage() -> None:
    """Reset accumulated LLM token usage counters for the current run."""
    with _state_lock:
        for k in _USAGE:
            _USAGE[k] = 0


def get_usage() -> dict[str, int]:
    """Return a snapshot of accumulated LLM call and token usage counters."""
    with _state_lock:
        return dict(_USAGE)


def _host_bypasses_proxy(host: str) -> bool:
    """Return True if *host* matches NO_PROXY / no_proxy or system bypass rules."""
    no_proxy = os.getenv("NO_PROXY") or os.getenv("no_proxy") or ""
    if no_proxy:
        for raw_entry in no_proxy.split(","):
            entry = raw_entry.strip().lower()
            if not entry:
                continue
            if entry == "*":
                return True
            bare = entry.lstrip(".")
            if host == bare or host.endswith(f".{bare}"):
                return True
    try:
        return bool(proxy_bypass(host))
    except Exception:
        return False


def _disable_thinking_requested() -> bool:
    return os.getenv("SKILL_ANYTHING_DISABLE_THINKING", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def _max_retries() -> int:
    raw = os.getenv("SKILL_ANYTHING_MAX_RETRIES", "5").strip()
    try:
        return max(0, min(20, int(raw)))
    except ValueError:
        return 5


def _request_timeout() -> float:
    raw = os.getenv("SKILL_ANYTHING_TIMEOUT", "90").strip()
    try:
        return max(10.0, min(600.0, float(raw)))
    except ValueError:
        return 90.0


def _record_usage(usage_obj: Any) -> int:
    """Record prompt, completion, cached, and reasoning tokens. Returns reasoning_tokens."""
    if usage_obj is None:
        return 0
    reasoning = 0
    if isinstance(usage_obj, dict):
        prompt = int(usage_obj.get("prompt_tokens") or 0)
        completion = int(usage_obj.get("completion_tokens") or 0)
        cached = int(usage_obj.get("prompt_cache_hit_tokens") or 0)
        details = usage_obj.get("prompt_tokens_details")
        if not cached and isinstance(details, dict):
            cached = int(details.get("cached_tokens") or 0)
        comp_details = usage_obj.get("completion_tokens_details")
        if isinstance(comp_details, dict):
            reasoning = int(comp_details.get("reasoning_tokens") or 0)
    else:
        prompt = int(getattr(usage_obj, "prompt_tokens", 0) or 0)
        completion = int(getattr(usage_obj, "completion_tokens", 0) or 0)
        cached = int(getattr(usage_obj, "prompt_cache_hit_tokens", 0) or 0)
        details = getattr(usage_obj, "prompt_tokens_details", None)
        if not cached and details is not None:
            cached = int(getattr(details, "cached_tokens", 0) or 0)
        comp_details = getattr(usage_obj, "completion_tokens_details", None)
        if comp_details is not None:
            reasoning = int(getattr(comp_details, "reasoning_tokens", 0) or 0)

    with _state_lock:
        _USAGE["calls"] += 1
        _USAGE["prompt_tokens"] += prompt
        _USAGE["completion_tokens"] += completion
        _USAGE["cached_tokens"] += cached
        _USAGE["reasoning_tokens"] += reasoning
    return reasoning


def image_generation_available(
    *,
    api_key: str | None = None,
    api_base: str | None = None,
    image_api_base: str | None = None,
) -> bool:
    """Return whether an image-capable endpoint appears to be configured.

    Text-only chat APIs (such as DeepSeek, Moonshot, Groq, or Anthropic) do not
    expose ``/images/generations``; skipping the guaranteed-404 call saves
    latency and avoids noisy warnings when ``SKILL_ANYTHING_IMAGE_API_BASE`` is
    not configured separately.
    """
    if api_key is None:
        _ensure_env()
        cfg = resolve_config()
        api_key = cfg["api_key"]
        api_base = cfg["api_base"]
        image_api_base = cfg["image_api_base"]

    if not api_key:
        return False
    if image_api_base:
        return True
    if not api_base:
        return True
    host = (urlparse(api_base).hostname or "").lower()
    if any(host == blocked or host.endswith(f".{blocked}") for blocked in _TEXT_ONLY_IMAGE_HOSTS):
        return False
    with _state_lock:
        if api_base.rstrip("/") in _IMAGE_API_UNSUPPORTED:
            return False
    return True


def _build_openai_client(api_key: str, api_base: str, explicit_proxy: str) -> Any | None:
    cache_key = (api_key, api_base, explicit_proxy)
    with _state_lock:
        existing = _CLIENT_CACHE.get(cache_key)
    if existing is not None:
        return existing

    try:
        from openai import OpenAI
    except ImportError:
        return None

    timeout_s = _request_timeout()
    # Use max_retries=0 so transient retries (503 overflow, 429 Retry-After,
    # connection resets) are handled once in chat() with consistent backoff.
    kwargs: dict[str, Any] = {"api_key": api_key, "max_retries": 0}
    if api_base:
        kwargs["base_url"] = api_base
    try:
        import httpx

        timeout_obj: Any = httpx.Timeout(timeout_s, connect=min(15.0, timeout_s))
        if explicit_proxy:
            kwargs["http_client"] = httpx.Client(proxy=explicit_proxy, timeout=timeout_obj)
        else:
            # Letting httpx inherit env vars preserves NO_PROXY for localhost/intranet hosts.
            kwargs["timeout"] = timeout_obj
    except ImportError:
        kwargs["timeout"] = timeout_s

    client = OpenAI(**kwargs)
    with _state_lock:
        _CLIENT_CACHE[cache_key] = client
    return client


def _get_client() -> tuple[Any, str]:
    """Return ``(OpenAI_client | None, model_name)``."""
    cfg = resolve_config()
    if not cfg["available"]:
        return None, cfg["model"]
    client = _build_openai_client(cfg["api_key"], cfg["api_base"], cfg["explicit_proxy"])
    return client, cfg["model"]


def _get_image_client() -> tuple[Any, str]:
    """Return ``(OpenAI_client | None, model_name)`` for image generation."""
    cfg = resolve_config()
    if not cfg["image_available"]:
        return None, cfg["image_model"]

    image_base = cfg["image_api_base"] or cfg["api_base"]
    client = _build_openai_client(cfg["api_key"], image_base, cfg["explicit_proxy"])
    return client, cfg["image_model"]


def _status_code(error: Exception) -> int | None:
    status = getattr(error, "status_code", None)
    if isinstance(status, int):
        return status
    resp = getattr(error, "response", None)
    resp_status = getattr(resp, "status_code", None)
    return resp_status if isinstance(resp_status, int) else None


def _is_json_mode_error(error: Exception) -> bool:
    """Return True when a provider rejects ``response_format`` with a 400 error."""
    if _status_code(error) != 400:
        return False
    msg = str(error).lower()
    return any(
        token in msg
        for token in ("response_format", "json_object", "json mode", "not support", "unsupported")
    )


def _is_extra_body_error(error: Exception) -> bool:
    """Return True when a provider rejects ``chat_template_kwargs`` with a 400 error."""
    if _status_code(error) != 400:
        return False
    msg = str(error).lower()
    return any(
        token in msg
        for token in ("chat_template_kwargs", "enable_thinking", "extra_body", "unrecognized", "unknown field")
    )


def _is_transient_error(error: Exception) -> bool:
    """Return True for retryable rate-limit, overload (503), or network reset errors."""
    status = _status_code(error)
    if status in (408, 429, 500, 502, 503, 504):
        return True
    if status is not None:
        return False
    if isinstance(error, (TimeoutError, ConnectionError)):
        return True
    name = type(error).__name__.lower()
    if any(tok in name for tok in ("timeout", "connect", "protocol", "network")):
        return True
    msg = str(error).lower()
    return any(
        tok in msg
        for tok in ("overflow", "reset by peer", "connection reset", "timed out", "temporarily unavailable")
    )


def _retry_delay(attempt: int, error: Exception) -> float:
    response = getattr(error, "response", None)
    headers = getattr(response, "headers", None)
    if headers is not None:
        retry_after = headers.get("retry-after") or headers.get("Retry-After")
        if retry_after:
            try:
                return max(0.2, min(30.0, float(retry_after)))
            except ValueError:
                pass
    # Load-balancer 503 overflow bursts (e.g. shared vLLM / Envoy gateways)
    # fail fast (<0.3s) when a single backend pod is saturated; retry briskly
    # instead of stalling for 12s per attempt, while keeping polite exponential
    # backoff for 429 rate limits.
    if _status_code(error) == 503:
        return min(2.0, 0.25 * (1.4**attempt) + random.uniform(0.0, 0.25))
    return min(12.0, 0.4 * (2**attempt) + random.uniform(0.0, 0.4))


def _effective_max_tokens(model: str, requested: int) -> int:
    """Reserve extra token headroom for chain-of-thought reasoning models."""
    if is_reasoning_model(model):
        return max(requested, 8192)
    return requested


def _should_use_json_mode(api_base: str, model: str, json_mode: bool) -> bool:
    if not json_mode or is_reasoning_model(model):
        return False
    with _state_lock:
        return (api_base, model) not in _JSON_MODE_UNSUPPORTED


def _mark_json_mode_unsupported(api_base: str, model: str) -> None:
    with _state_lock:
        _JSON_MODE_UNSUPPORTED.add((api_base, model))


def _should_disable_thinking(api_base: str, model: str) -> bool:
    if not _disable_thinking_requested():
        return False
    with _state_lock:
        return (api_base, model) not in _EXTRA_BODY_UNSUPPORTED


def _mark_extra_body_unsupported(api_base: str, model: str) -> None:
    with _state_lock:
        _EXTRA_BODY_UNSUPPORTED.add((api_base, model))


def _message_has_reasoning(message: Any, reasoning_tokens: int) -> bool:
    if reasoning_tokens > 0:
        return True
    if isinstance(message, dict):
        return bool(message.get("reasoning") or message.get("reasoning_content"))
    if getattr(message, "reasoning", None) or getattr(message, "reasoning_content", None):
        return True
    extra = getattr(message, "model_extra", None)
    if isinstance(extra, dict):
        return bool(extra.get("reasoning") or extra.get("reasoning_content"))
    return False


def chat(
    messages: list[dict[str, str]],
    *,
    temperature: float = 0.2,
    max_tokens: int = 4096,
    model: str | None = None,
    json_mode: bool = False,
) -> str | None:
    """Send a chat completion request; returns response text or *None* on failure.

    Supports OpenAI, DeepSeek (``deepseek-chat``, ``deepseek-reasoner``, and
    hybrid thinking models such as DeepSeek V4 / Qwen3 on vLLM), Moonshot,
    OpenRouter, Ollama, and any OpenAI-compatible endpoint. Automatically
    retries transient 429/502/503/504 errors and expands ``max_tokens`` once if
    a hybrid thinking model exhausts its token budget inside reasoning.
    """
    client, configured_model = _get_client()
    cfg = resolve_config()
    selected_model = model or configured_model
    api_base = cfg["api_base"] or "https://api.openai.com/v1"
    eff_max_tokens = _effective_max_tokens(selected_model, max_tokens)
    use_json = _should_use_json_mode(api_base, selected_model, json_mode)
    disable_thinking = _should_disable_thinking(api_base, selected_model)
    max_retries = _max_retries()

    if client is None and not cfg["api_key"]:
        return None

    def _invoke(
        *,
        with_json_mode: bool,
        with_disable_thinking: bool,
        token_limit: int,
    ) -> tuple[str | None, str | None, bool]:
        if client is None:
            import httpx

            timeout_s = _request_timeout()
            client_kwargs: dict[str, Any] = {
                "timeout": httpx.Timeout(timeout_s, connect=min(15.0, timeout_s)),
            }
            if cfg["explicit_proxy"]:
                client_kwargs["proxy"] = cfg["explicit_proxy"]

            request_data: dict[str, Any] = {
                "model": selected_model,
                "messages": messages,
                "max_tokens": token_limit,
            }
            if _allows_custom_temperature(selected_model):
                request_data["temperature"] = temperature
            if with_json_mode:
                request_data["response_format"] = {"type": "json_object"}
            if with_disable_thinking:
                request_data["chat_template_kwargs"] = {"enable_thinking": False}

            with httpx.Client(**client_kwargs) as http_client:
                response = http_client.post(
                    f"{api_base.rstrip('/')}/chat/completions",
                    headers={"Authorization": f"Bearer {cfg['api_key']}"},
                    json=request_data,
                )
                response.raise_for_status()
                data = response.json()

            reasoning_tokens = _record_usage(data.get("usage"))
            choice = data["choices"][0]
            msg = choice["message"]
            raw_content = msg.get("content")
            finish_reason = choice.get("finish_reason")
            has_reasoning = _message_has_reasoning(msg, reasoning_tokens)
            return raw_content, finish_reason, has_reasoning

        request_kwargs: dict[str, Any] = {
            "model": selected_model,
            "messages": messages,
            "max_tokens": token_limit,
        }
        if _allows_custom_temperature(selected_model):
            request_kwargs["temperature"] = temperature
        if with_json_mode:
            request_kwargs["response_format"] = {"type": "json_object"}
        if with_disable_thinking:
            request_kwargs["extra_body"] = {"chat_template_kwargs": {"enable_thinking": False}}

        resp = client.chat.completions.create(**request_kwargs)
        reasoning_tokens = _record_usage(getattr(resp, "usage", None))
        choice = resp.choices[0]
        msg = choice.message
        raw_content = getattr(msg, "content", None)
        finish_reason = getattr(choice, "finish_reason", None)
        has_reasoning = _message_has_reasoning(msg, reasoning_tokens)
        return raw_content, finish_reason, has_reasoning

    def _invoke_with_retries(token_limit: int) -> tuple[str | None, str | None, bool]:
        nonlocal use_json, disable_thinking
        for attempt in range(max_retries + 1):
            try:
                return _invoke(
                    with_json_mode=use_json,
                    with_disable_thinking=disable_thinking,
                    token_limit=token_limit,
                )
            except Exception as err:
                if use_json and _is_json_mode_error(err):
                    _mark_json_mode_unsupported(api_base, selected_model)
                    use_json = False
                    continue
                if disable_thinking and _is_extra_body_error(err):
                    _mark_extra_body_unsupported(api_base, selected_model)
                    disable_thinking = False
                    continue
                if _is_transient_error(err) and attempt < max_retries:
                    delay = _retry_delay(attempt, err)
                    log.debug(
                        "Transient LLM error on %s (%s); retrying in %.2fs (%d/%d)",
                        selected_model,
                        err,
                        delay,
                        attempt + 1,
                        max_retries,
                    )
                    time.sleep(delay)
                    continue
                raise
        return None, None, False  # pragma: no cover

    raw_content, finish_reason, has_reasoning = _invoke_with_retries(eff_max_tokens)
    cleaned = _strip_thinking_tags(raw_content) if raw_content else ""

    # Hybrid thinking models (e.g. DeepSeek V4.x, Qwen3) consume max_tokens on
    # chain-of-thought reasoning. If thinking exhausted the budget before
    # producing complete output, automatically expand max_tokens once.
    if (
        finish_reason == "length"
        and eff_max_tokens < 16384
        and (not cleaned or (has_reasoning and json_mode))
    ):
        expanded = min(16384, max(eff_max_tokens * 3, 8192))
        log.debug(
            "Model %s hit length limit with reasoning=%s; retrying with max_tokens=%d",
            selected_model,
            has_reasoning,
            expanded,
        )
        raw_content, _, _ = _invoke_with_retries(expanded)
        cleaned = _strip_thinking_tags(raw_content) if raw_content else ""

    return cleaned or None


def ping(*, model: str | None = None) -> tuple[bool, str]:
    """Run a tiny connectivity check against the configured LLM endpoint."""
    if not is_available():
        return False, "No API key configured."
    try:
        reply = chat(
            [{"role": "user", "content": "Reply with the single word OK."}],
            temperature=0.0,
            max_tokens=256,
            model=model,
            json_mode=False,
        )
        if reply:
            return True, reply[:80]
        return False, "Empty response returned from endpoint."
    except Exception as exc:
        return False, str(exc)


def generate_image(
    prompt: str,
    *,
    size: str = "1024x1024",
    output_path: str | None = None,
) -> str | None:
    """Generate an image from a text prompt.

    Returns the file path if output_path is given, otherwise the URL.
    Returns None cleanly when no image-capable backend is configured.
    """
    client, model = _get_image_client()
    if client is None:
        return None

    try:
        kwargs: dict[str, Any] = {
            "model": model,
            "prompt": prompt,
            "n": 1,
            "size": size,
        }
        if output_path:
            kwargs["response_format"] = "b64_json"

        resp = client.images.generate(**kwargs)

        if output_path:
            b64_data = resp.data[0].b64_json
            if b64_data:
                Path(output_path).parent.mkdir(parents=True, exist_ok=True)
                with open(output_path, "wb") as f:
                    f.write(base64.b64decode(b64_data))
                return output_path
            return None
        else:
            return resp.data[0].url
    except Exception as e:
        if _status_code(e) in (404, 405, 501):
            cfg = resolve_config()
            image_base = (cfg["image_api_base"] or cfg["api_base"] or "").rstrip("/")
            if image_base:
                with _state_lock:
                    _IMAGE_API_UNSUPPORTED.add(image_base)
            log.info("Image endpoint not exposed (%s); falling back to Mermaid concept map.", e)
        else:
            log.warning("Image generation failed: %s", e)
        return None


def is_available() -> bool:
    """Check whether an LLM backend is configured."""
    return bool(resolve_config()["available"])
