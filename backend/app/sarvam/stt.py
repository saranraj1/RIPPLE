from __future__ import annotations

import json
import time
from typing import Any

import httpx

from app.core.config import settings
from app.sarvam.client import SarvamRequestError, sarvam_request

# Minimum language confidence to trust auto-detected transcripts (live silence probe hit 0.228; real speech hit 1.0)
MIN_LANGUAGE_PROBABILITY = 0.45


def _looks_like_hallucination_loop(text: str) -> bool:
    """Detect repetitive ASR silence hallucinations (e.g. 'ஒரு 100 rupees-க்கு ஒரு 100 rupees-க்கு ...')."""
    words = text.strip().split()
    if len(words) < 9:
        return False
    # Check if any 3-word phrase repeats >= 3 times
    counts: dict[tuple[str, str, str], int] = {}
    for i in range(len(words) - 2):
        tri = (words[i], words[i + 1], words[i + 2])
        counts[tri] = counts.get(tri, 0) + 1
        if counts[tri] >= 3:
            return True
    return False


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

    Live-verified 2026-12-25:
    - Omitting default keyterms prevents Saaras v4 silence hallucinations ('100 rupees-க்கு' loops)
      while preserving 1.0 confidence accuracy on real Tanglish speech.
    - Audio > 30s returns HTTP 400 invalid_request_error.
    """
    multipart_fields: list[tuple[str, Any]] = [
        ("model", (None, "saaras:v4")),
        ("language_code", (None, language_code)),
        ("mode", (None, mode)),
    ]
    if keyterms:
        multipart_fields.append(("keyterms", (None, json.dumps(keyterms[:50]))))
    multipart_fields.append(("file", (filename, audio_bytes, content_type)))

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
    transcript = str(body.get("transcript", "") or "").strip()
    lang_prob = body.get("language_probability")

    if (
        not transcript
        or (isinstance(lang_prob, (int, float)) and lang_prob < MIN_LANGUAGE_PROBABILITY)
        or _looks_like_hallucination_loop(transcript)
    ):
        raise SarvamRequestError(
            "No clear speech detected (mic may be muted, silent, or wrong input device). "
            "Check your microphone settings and try again, or type below."
        )

    return {
        "request_id": body.get("request_id"),
        "transcript": transcript,
        "language_code": body.get("language_code"),
        "language_probability": lang_prob,
        "latency_ms": latency_ms,
    }
