from __future__ import annotations

import time
from typing import Any

import httpx

from app.core.config import settings
from app.sarvam.client import SarvamUnavailableError, sarvam_request


async def chat_json(
    messages: list[dict[str, str]],
    *,
    model: str = "sarvam-105b-conversations",
    temperature: float = 0.0,
    max_tokens: int = 512,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Call POST https://api.sarvam.ai/v2/chat/completions with json_object mode.

    Live-verified 2026-12-24:
    - response_format={"type": "json_object"} + explicit schema & 2 Tanglish few-shots
      scored 10/10 valid JSON, 10/10 Pydantic v2 pass, p50 324.5 ms, 0 reasoning leaks.
    - Avoid json_schema strict=False (stalled 3/10 on whitespace after "pain": ).
    """
    payload = {
        "model": model,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "messages": messages,
        "response_format": {"type": "json_object"},
    }
    t0 = time.perf_counter()
    resp = await sarvam_request(
        "POST",
        f"{settings.sarvam_v2_base_url}/chat/completions",
        timeout_s=settings.llm_timeout_s,
        json_body=payload,
        transport=transport,
    )
    latency_ms = round((time.perf_counter() - t0) * 1000, 1)
    try:
        data = resp.json()
        if not isinstance(data, dict):
            raise ValueError("LLM response JSON is not an object.")
        choices = data.get("choices")
        choice = choices[0] if isinstance(choices, list) and choices and isinstance(choices[0], dict) else {}
        message = choice.get("message") if isinstance(choice.get("message"), dict) else {}
    except (ValueError, TypeError, AttributeError) as exc:
        raise SarvamUnavailableError("Sarvam LLM returned an invalid JSON payload.") from exc

    if choice.get("finish_reason") == "length":
        raise SarvamUnavailableError("Sarvam LLM response was truncated (max_tokens reached).")

    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise SarvamUnavailableError("Sarvam LLM returned empty or non-string content.")
    return {
        "content": content,
        "latency_ms": latency_ms,
        "model": model,
    }
