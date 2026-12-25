from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

import httpx

from app.core.config import settings
from app.core.languages import normalize_language_code
from app.sarvam.client import SarvamRequestError, SarvamUnavailableError, sarvam_request
from app.sarvam.stt import ALLOWED_AUDIO_MIME_TYPES

# Domain vocabulary to keep Indian food & gym terminology crisp in Dictate output
RIPPLE_VOCABULARY: list[dict[str, str]] = [
    {"word": "idli"},
    {"word": "dosa"},
    {"word": "sambar"},
    {"word": "sundal"},
    {"word": "ragi"},
    {"word": "pongal"},
    {"word": "adai"},
    {"word": "chapati"},
    {"word": "paneer"},
    {"word": "soya chunks"},
    {"word": "whey"},
    {"word": "kadalai mittai"},
    {"word": "landmine press"},
    {"word": "goblet squat"},
    {"word": "glute bridge"},
    {"word": "bird dog"},
    {"word": "RIR"},
    {"word": "RDL"},
]


async def dictate_audio(
    audio_bytes: bytes,
    *,
    filename: str = "dictate.webm",
    content_type: str = "audio/webm",
    language_code: str = "ta-IN",
    context_text: str | None = None,
    mode: str = "codemix",
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Transcribe and clean speech via Sarvam Dictate (POST /v2/dictate)."""
    if not audio_bytes:
        raise SarvamRequestError("Audio clip is empty.")
    if len(audio_bytes) > settings.max_audio_bytes:
        limit_mb = round(settings.max_audio_bytes / (1024 * 1024), 1)
        raise SarvamRequestError(f"Audio clip exceeds maximum allowed size ({limit_mb} MB).")

    mime = (content_type or "audio/webm").split(";", 1)[0].strip().lower() or "audio/webm"
    if mime not in ALLOWED_AUDIO_MIME_TYPES:
        raise SarvamRequestError(f"Unsupported audio type ({mime}).")
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", Path(filename or "dictate.webm").name)[:80] or "dictate.webm"
    lang = normalize_language_code(language_code)
    context_payload = {
        "text": (context_text or "Indian fitness, hostel meals, workout sets, and daily soreness check-in.")[:1500]
    }
    style_payload = {"preset": "clean"}

    files: list[tuple[str, Any]] = [
        ("file", (safe_name, audio_bytes, mime)),
        ("language_code", (None, lang)),
        ("mode", (None, mode)),
        ("vocabulary", (None, json.dumps(RIPPLE_VOCABULARY, ensure_ascii=False))),
        ("context", (None, json.dumps(context_payload, ensure_ascii=False))),
        ("style", (None, json.dumps(style_payload))),
    ]

    t0 = time.perf_counter()
    resp = await sarvam_request(
        "POST",
        f"{settings.sarvam_v2_base_url}/dictate",
        files=files,
        timeout_s=settings.stt_timeout_s,
        transport=transport,
    )
    latency_ms = round((time.perf_counter() - t0) * 1000, 1)
    try:
        payload = resp.json()
    except ValueError as exc:
        raise SarvamUnavailableError("Sarvam Dictate returned invalid JSON.") from exc

    if not isinstance(payload, dict):
        raise SarvamUnavailableError("Sarvam Dictate returned unexpected payload.")

    text = str(
        payload.get("text")
        or payload.get("transcript")
        or payload.get("dictated_text")
        or ""
    ).strip()
    return {
        "text": text,
        "language_code": lang,
        "latency_ms": latency_ms,
        "product": "sarvam_dictate",
    }
