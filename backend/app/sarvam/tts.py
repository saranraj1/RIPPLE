from __future__ import annotations

import base64
import binascii
import hashlib
import time
from typing import Any

import httpx
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import TTSCache
from app.db.seed import utc_now_iso
from app.planner.templates import tts_text_normalizer
from app.sarvam.client import SarvamUnavailableError, sarvam_request

MAX_TTS_CACHE_ROWS = 500


def make_tts_cache_key(
    text: str,
    *,
    model: str = "bulbul:v3",
    speaker: str = "ratan",
    language_code: str = "ta-IN",
    pace: float = 1.0,
    output_audio_codec: str = "wav",
) -> str:
    raw = f"{model}|{speaker}|{language_code}|{pace:.2f}|{output_audio_codec}|{text}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _prune_tts_cache(db: Session, max_rows: int = MAX_TTS_CACHE_ROWS) -> None:
    count = db.scalar(select(func.count()).select_from(TTSCache)) or 0
    if count <= max_rows:
        return
    overflow = count - max_rows
    oldest_keys = db.scalars(
        select(TTSCache.cache_key).order_by(TTSCache.created_at.asc()).limit(overflow)
    ).all()
    if oldest_keys:
        db.execute(delete(TTSCache).where(TTSCache.cache_key.in_(oldest_keys)))
        db.commit()


def _is_valid_wav(audio_bytes: bytes) -> bool:
    return len(audio_bytes) >= 12 and audio_bytes[:4] == b"RIFF" and audio_bytes[8:12] == b"WAVE"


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
    codec = "wav"
    normalized = tts_text_normalizer(text)
    if not normalized:
        raise ValueError("TTS text cannot be empty.")
    if len(normalized) > 2500:
        raise ValueError("TTS text exceeds 2,500 character limit.")
    if not (0.5 <= pace <= 2.0):
        raise ValueError("pace must be between 0.5 and 2.0.")

    cache_key = make_tts_cache_key(
        normalized,
        model=model,
        speaker=speaker,
        language_code=language_code,
        pace=pace,
        output_audio_codec=codec,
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
        "output_audio_codec": codec,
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
    try:
        data = resp.json()
        if not isinstance(data, dict):
            raise ValueError("TTS response JSON is not an object.")
    except (ValueError, TypeError) as exc:
        raise SarvamUnavailableError("Sarvam TTS returned an invalid JSON payload.") from exc

    audios = data.get("audios") or []
    if not isinstance(audios, list) or not audios:
        raise SarvamUnavailableError("Sarvam TTS returned empty audios array.")

    raw_audio = audios[0]
    if not isinstance(raw_audio, str) or not raw_audio.strip():
        raise SarvamUnavailableError("Sarvam TTS returned empty audio content.")
    audio_b64 = raw_audio.strip()
    try:
        audio_bytes = base64.b64decode(audio_b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise SarvamUnavailableError("Sarvam TTS returned invalid base64 audio.") from exc
    if not _is_valid_wav(audio_bytes):
        raise SarvamUnavailableError("Sarvam TTS returned corrupted or non-WAV audio.")

    try:
        db.add(TTSCache(cache_key=cache_key, audio_bytes=audio_bytes, codec=codec, created_at=utc_now_iso()))
        db.commit()
        _prune_tts_cache(db)
    except IntegrityError:
        db.rollback()
        existing = db.get(TTSCache, cache_key)
        if existing is not None:
            return {
                "audio_base64": base64.b64encode(existing.audio_bytes).decode("ascii"),
                "codec": existing.codec,
                "cached": True,
                "latency_ms": ms,
                "normalized_text": normalized,
            }

    return {
        "audio_base64": audio_b64,
        "codec": codec,
        "cached": False,
        "latency_ms": ms,
        "normalized_text": normalized,
    }
