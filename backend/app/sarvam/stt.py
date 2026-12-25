from __future__ import annotations

import json
import re
import time
from typing import Any

import httpx

from app.core.config import settings
from app.sarvam.client import SarvamRequestError, SarvamUnavailableError, sarvam_request

# Minimum language confidence to trust auto-detected transcripts (live silence probe hit 0.228; real speech hit 1.0)
MIN_LANGUAGE_PROBABILITY = 0.45
_PUNCT_RE = re.compile(r"[^\w\s\u0B80-\u0BFF]")


def _looks_like_hallucination_loop(text: str) -> bool:
    """Detect repetitive ASR silence hallucinations (1-, 2-, or 3-word loops)."""
    cleaned = _PUNCT_RE.sub(" ", text.strip().lower())
    words = [w for w in cleaned.split() if w]
    if len(words) < 4:
        return False

    # 1-word loop (e.g. "um um um um")
    run = 1
    for i in range(1, len(words)):
        if words[i] == words[i - 1]:
            run += 1
            if run >= 4:
                return True
        else:
            run = 1

    # 2-word loop repeated >= 3 times (e.g. "100 rupees 100 rupees 100 rupees")
    if len(words) >= 6:
        bi_counts: dict[tuple[str, str], int] = {}
        for i in range(len(words) - 1):
            bi = (words[i], words[i + 1])
            bi_counts[bi] = bi_counts.get(bi, 0) + 1
            if bi_counts[bi] >= 3:
                return True

    # 3-word loop repeated >= 3 times
    if len(words) >= 9:
        tri_counts: dict[tuple[str, str, str], int] = {}
        for i in range(len(words) - 2):
            tri = (words[i], words[i + 1], words[i + 2])
            tri_counts[tri] = tri_counts.get(tri, 0) + 1
            if tri_counts[tri] >= 3:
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
    if not audio_bytes:
        raise SarvamRequestError("Audio payload cannot be empty.")
    if len(audio_bytes) > settings.max_audio_bytes:
        raise SarvamRequestError("Audio payload exceeds maximum allowed size.")

    clean_mime = (content_type or "audio/webm").split(";", 1)[0].strip().lower() or "audio/webm"
    clean_name = re.sub(r"[/\\:\x00-\x1f]+", "_", (filename or "recording.webm")).strip() or "recording.webm"

    multipart_fields: list[tuple[str, Any]] = [
        ("model", (None, "saaras:v4")),
        ("language_code", (None, language_code)),
        ("mode", (None, mode)),
    ]
    if keyterms:
        multipart_fields.append(("keyterms", (None, json.dumps(keyterms[:50]))))
    multipart_fields.append(("file", (clean_name, audio_bytes, clean_mime)))

    t0 = time.perf_counter()
    resp = await sarvam_request(
        "POST",
        f"{settings.sarvam_base_url}/speech-to-text",
        timeout_s=settings.stt_timeout_s,
        files=multipart_fields,
        transport=transport,
    )
    latency_ms = round((time.perf_counter() - t0) * 1000, 1)
    try:
        body = resp.json()
        if not isinstance(body, dict):
            raise ValueError("STT response JSON is not an object.")
    except (ValueError, TypeError) as exc:
        raise SarvamUnavailableError("Sarvam STT returned an invalid JSON payload.") from exc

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
