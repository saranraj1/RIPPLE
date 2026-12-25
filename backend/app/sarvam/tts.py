from __future__ import annotations

import base64
import hashlib
import time
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import TTSCache
from app.db.seed import utc_now_iso
from app.planner.templates import tts_text_normalizer
from app.sarvam.client import sarvam_request


def make_tts_cache_key(
    text: str,
    *,
    model: str = "bulbul:v3",
    speaker: str = "ratan",
    language_code: str = "ta-IN",
    pace: float = 1.0,
) -> str:
    raw = f"{model}|{speaker}|{language_code}|{pace:.2f}|{text}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


async def synthesize_speech_cached(
    db: Session,
    text: str,
    *,
    model: str = "bulbul:v3",
    speaker: str = "ratan",
    language_code: str = "ta-IN",
    pace: float = 1.0,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Call POST https://api.sarvam.ai/text-to-speech with SQLite SHA-256 caching.

    Live-verified 2026-12-24: returns {"request_id": ..., "audios": ["<base64>"]}.
    """
    normalized = tts_text_normalizer(text)
    if not normalized:
        raise ValueError("TTS text cannot be empty.")
    if len(normalized) > 2500:
        raise ValueError("TTS text exceeds 2,500 character limit.")
    if not (0.5 <= pace <= 2.0):
        raise ValueError("pace must be between 0.5 and 2.0.")

    cache_key = make_tts_cache_key(
        normalized, model=model, speaker=speaker, language_code=language_code, pace=pace
    )
    t0 = time.perf_counter()
    hit = db.get(TTSCache, cache_key)
    if hit is not None:
        ms = round((time.perf_counter() - t0) * 1000, 1)
        return {
            "audio_base64": base64.b64encode(hit.audio_bytes).decode("ascii"),
            "codec": hit.codec,
            "cached": True,
            "latency_ms": ms,
            "normalized_text": normalized,
        }

    payload = {
        "text": normalized,
        "language_code": language_code,
        "model": model,
        "speaker": speaker,
        "pace": pace,
        "output_audio_codec": "wav",
        "enable_preprocessing": True,
    }
    resp = await sarvam_request(
        "POST",
        f"{settings.sarvam_base_url}/text-to-speech",
        timeout_s=settings.tts_timeout_s,
        json_body=payload,
        transport=transport,
    )
    ms = round((time.perf_counter() - t0) * 1000, 1)
    audios = resp.json().get("audios") or []
    if not audios:
        raise RuntimeError("Sarvam TTS returned empty audios array.")

    audio_b64 = str(audios[0])
    audio_bytes = base64.b64decode(audio_b64)
    db.add(TTSCache(cache_key=cache_key, audio_bytes=audio_bytes, codec="wav", created_at=utc_now_iso()))
    db.commit()

    return {
        "audio_base64": audio_b64,
        "codec": "wav",
        "cached": False,
        "latency_ms": ms,
        "normalized_text": normalized,
    }
