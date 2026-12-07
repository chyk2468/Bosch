"""LLM client: LiteLLM (provider set by LLM_MODEL in .env) + a disk cache so reruns are free
and the demo works offline.

cached_completion(...) returns a LiteLLM ModelResponse-like object with .choices[0].message.
Cache key: sha1(model + messages + tools). Files: data/cache/llm/<key>.json
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace

from dotenv import load_dotenv

load_dotenv(Path(".env"))
CACHE = Path("data/cache/llm")
MODEL = os.getenv("LLM_MODEL") or "anthropic/claude-haiku-5-5"


def has_key() -> bool:
    provider = MODEL.split("/")[0].lower()
    name = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY", "gemini": "GEMINI_API_KEY",
            "groq": "GROQ_API_KEY"}.get(provider, "ANTHROPIC_API_KEY")
    return bool(os.getenv(name, "").strip())


def _key(model: str, messages: list, tools: list | None) -> str:
    blob = json.dumps({"m": model, "msgs": messages, "tools": tools}, sort_keys=True, default=str)
    return hashlib.sha1(blob.encode()).hexdigest()


def _to_ns(d):
    if isinstance(d, dict):
        return SimpleNamespace(**{k: _to_ns(v) for k, v in d.items()})
    if isinstance(d, list):
        return [_to_ns(x) for x in d]
    return d


def _plain_msg(m) -> dict:
    """Messages may be dicts or LiteLLM Message objects; store them as plain dicts."""
    if isinstance(m, dict):
        return m
    d = {"role": m.role, "content": m.content}
    if getattr(m, "tool_calls", None):
        d["tool_calls"] = [{"id": c.id, "type": "function",
                            "function": {"name": c.function.name, "arguments": c.function.arguments}}
                           for c in m.tool_calls]
    return d


def cached_completion(model: str | None = None, messages: list | None = None, tools: list | None = None,
                      temperature: float = 0, **kw):
    model = model or MODEL
    messages = [_plain_msg(m) for m in (messages or [])]
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{_key(model, messages, tools)}.json"
    if path.exists():
        return _to_ns(json.loads(path.read_text(encoding="utf-8")))
    if not has_key():
        raise RuntimeError("no API key for " + model + " in .env and no cached answer")
    import litellm  # imported lazily: slow to import and not needed for cached runs

    import time

    for attempt in range(6):  # free tiers (e.g. Groq) rate-limit per minute: wait and retry
        try:
            resp = litellm.completion(model=model, messages=messages, tools=tools, temperature=temperature, **kw)
            break
        except litellm.RateLimitError:
            if attempt == 5:
                raise
            time.sleep(15 * (attempt + 1))
    msg = resp.choices[0].message
    data = {"choices": [{"message": _plain_msg(msg)}], "model": model,
            "usage": getattr(resp, "usage", None) and dict(resp.usage)}
    path.write_text(json.dumps(data, default=str, indent=1), encoding="utf-8")
    return _to_ns(data)


if __name__ == "__main__":  # smoke test: one tool call
    tools = [{"type": "function", "function": {"name": "echo", "description": "Echo a word",
              "parameters": {"type": "object", "properties": {"word": {"type": "string"}}, "required": ["word"]}}}]
    r = cached_completion(messages=[{"role": "user", "content": "Call echo with the word 'pulse'."}], tools=tools)
    m = r.choices[0].message
    print("model:", MODEL, "| tool calls:", [(c.function.name, c.function.arguments) for c in (m.tool_calls or [])])
