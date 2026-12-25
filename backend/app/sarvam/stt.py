from __future__ import annotations

import json
import time
from typing import Any

import httpx

from app.core.config import settings
from app.sarvam.client import sarvam_request

RIPPLE_KEYTERMS: list[str] = [
    "idli",
    "dosa",
    "sambar",
    "chutney",
    "chapati",
    "rice",
    "dal",
    "curd",
    "paneer",
    "egg",
    "eggs",
    "milk",
    "biryani",
    "keerai",
    "dumbbells",
    "chest",
    "legs",
    "shoulder",
    "workout",
    "dinner",
    "lunch",
    "breakfast",
    "rupees",
    "minutes",
    "sore",
]


async def transcribe_audio(
    audio_bytes: bytes,
    filename: str = "recording.webm",
    content_type: str = "audio/webm",
    *,
    language_code: str = "unknown",
    mode: str = "codemix",
    keyterms: list[str] | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Call POST https://api.sarvam.ai/speech-to-text (saaras:v4, mode='codemix').

    Live-verified 2026-12-24:
    - keyterms MUST be JSON-encoded array string (repeated form keys return HTTP 400).
    - Audio > 30s returns HTTP 400 invalid_request_error.
    """
    terms = (keyterms if keyterms is not None else RIPPLE_KEYTERMS)[:50]
    multipart_fields: list[tuple[str, Any]] = [
        ("model", (None, "saaras:v4")),
        ("language_code", (None, language_code)),
        ("mode", (None, mode)),
        ("keyterms", (None, json.dumps(terms))),
        ("file", (filename, audio_bytes, content_type)),
    ]

    t0 = time.perf_counter()
    resp = await sarvam_request(
        "POST",
        f"{settings.sarvam_base_url}/speech-to-text",
        timeout_s=settings.stt_timeout_s,
        files=multipart_fields,
        transport=transport,
    )
    latency_ms = round((time.perf_counter() - t0) * 1000, 1)
    body = resp.json()
    return {
        "request_id": body.get("request_id"),
        "transcript": body.get("transcript", ""),
        "language_code": body.get("language_code"),
        "language_probability": body.get("language_probability"),
        "latency_ms": latency_ms,
    }
