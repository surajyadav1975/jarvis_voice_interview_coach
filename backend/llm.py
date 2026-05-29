"""LLM client wrapping any OpenAI-compatible endpoint.

This single abstraction lets us point at:
  - Groq's hosted open-weight models  (default, free, instant)
  - A self-hosted vLLM server on JarvisLabs  (production deployment)
  - Ollama running locally  (offline development)

without changing a single line of application code.
"""

from __future__ import annotations

import os
import time

from openai import OpenAI

_CLIENT: OpenAI | None = None


def _get_client() -> OpenAI:
    global _CLIENT
    if _CLIENT is None:
        base_url = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
        api_key = os.getenv("LLM_API_KEY", "not-needed")
        _CLIENT = OpenAI(base_url=base_url, api_key=api_key)
    return _CLIENT


def generate_reply(messages: list[dict]) -> tuple[str, float]:
    """Send the message list to the LLM and return (text, elapsed_seconds)."""
    client = _get_client()
    model = os.getenv("LLM_MODEL", "llama-3.1-8b-instant")

    t0 = time.perf_counter()
    resp = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=0.6,
        max_tokens=200,   # keep replies short - they will be spoken aloud
    )
    elapsed = time.perf_counter() - t0

    text = (resp.choices[0].message.content or "").strip()
    return text, elapsed
