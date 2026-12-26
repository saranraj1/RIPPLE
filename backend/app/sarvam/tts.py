from __future__ import annotations

import base64
import binascii
import hashlib
import logging
import math
import re
import time
from typing import Any

import httpx
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.db.models import TTSCache
from app.db.seed import utc_now_iso
from app.planner.templates import tts_text_normalizer
from app.sarvam.client import (
    SarvamAuthError,
    SarvamRateLimitError,
    SarvamRequestError,
    SarvamUnavailableError,
    sarvam_request,
)

MAX_TTS_CACHE_ROWS = 500
MAX_CLONE_TEXT_CHARS = 1000
MAX_TTS_AUDIO_BYTES = 10 * 1024 * 1024  # 10 MB decoded cap
ALLOWED_TTS_MODELS = frozenset({"bulbul:v3"})
ALLOWED_TTS_SPEAKERS = frozenset({"ratan", "ishita"})
_BCP47_RE = re.compile(r"^[a-z]{2,3}-[A-Z]{2}$")
_VOICE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
logger = logging.getLogger(__name__)


def make_tts_cache_key(
    text: str,
    *,
    model: str = "bulbul:v3",
    speaker: str = "ratan",
    language_code: str = "ta-IN",
    pace: float = 1.0,
    output_audio_codec: str = "wav",
    voice_id: str = "",
) -> str:
    clean_voice = str(voice_id or "").strip()
    if clean_voice:
        raw = f"clone|{clean_voice}|{language_code}|{output_audio_codec}|{text}"
    else:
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


def _store_tts_cache(db: Session, cache_key: str, audio_bytes: bytes, codec: str) -> str | None:
    """Persist TTS audio to SQLite cache; return existing base64 on unique-key race."""
    try:
        with db.begin_nested():
            db.add(TTSCache(cache_key=cache_key, audio_bytes=audio_bytes, codec=codec, created_at=utc_now_iso()))
            db.flush()
        db.commit()
        _prune_tts_cache(db)
        return None
    except IntegrityError:
        existing = db.get(TTSCache, cache_key)
        if existing is not None:
            return base64.b64encode(existing.audio_bytes).decode("ascii")
        return None


async def _extract_and_validate_wav(resp: httpx.Response, *, source_label: str) -> tuple[str, bytes]:
    try:
        data = resp.json()
        if not isinstance(data, dict):
            raise ValueError(f"{source_label} response JSON is not an object.")
    except (ValueError, TypeError) as exc:
        raise SarvamUnavailableError(f"Sarvam {source_label} returned an invalid JSON payload.") from exc

    raw_audio: Any = None
    audios = data.get("audios")
    if isinstance(audios, list) and audios:
        raw_audio = audios[0]
    elif isinstance(data.get("audio"), str):
        raw_audio = data.get("audio")
    elif isinstance(data.get("audio_base64"), str):
        raw_audio = data.get("audio_base64")

    if not isinstance(raw_audio, str) or not raw_audio.strip():
        raise SarvamUnavailableError(f"Sarvam {source_label} returned empty audio content.")
    audio_b64 = raw_audio.strip()
    max_b64_len = (MAX_TTS_AUDIO_BYTES * 4 // 3) + 4
    if len(audio_b64) > max_b64_len:
        raise SarvamUnavailableError(f"Sarvam {source_label} returned audio exceeding size limit.")
    try:
        audio_bytes = base64.b64decode(audio_b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise SarvamUnavailableError(f"Sarvam {source_label} returned invalid base64 audio.") from exc
    if len(audio_bytes) > MAX_TTS_AUDIO_BYTES:
        raise SarvamUnavailableError(f"Sarvam {source_label} returned audio exceeding size limit.")
    if not _is_valid_wav(audio_bytes):
        raise SarvamUnavailableError(f"Sarvam {source_label} returned corrupted or non-WAV audio.")
    return audio_b64, audio_bytes


async def synthesize_speech_cached(
    db: Session,
    text: str,
    *,
    model: str = "bulbul:v3",
    speaker: str = "ratan",
    language_code: str = "ta-IN",
    pace: float = 1.0,
    voice_id: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Call Sarvam Instant Voice Cloning (/voices/clone) when configured, else /text-to-speech (bulbul:v3).

    Includes SQLite SHA-256 caching and graceful fallback to bulbul:v3 (ratan/ishita) if cloning
    is unset, text exceeds 1,000 chars, or the clone endpoint fails.
    """
    codec = "wav"
    normalized = tts_text_normalizer(text)
    if not normalized:
        raise ValueError("TTS text cannot be empty.")
    if len(normalized) > 2500:
        raise ValueError("TTS text exceeds 2,500 character limit.")

    clean_model = str(model or "").strip()
    if clean_model not in ALLOWED_TTS_MODELS:
        raise SarvamRequestError(f"Unsupported TTS model ({clean_model}).")

    clean_speaker = str(speaker or "").strip().lower()
    if clean_speaker not in ALLOWED_TTS_SPEAKERS:
        raise SarvamRequestError(f"Unsupported TTS speaker ({clean_speaker}).")

    clean_lang = str(language_code or "").strip()
    if not _BCP47_RE.match(clean_lang):
        raise SarvamRequestError(f"Invalid TTS language_code ({clean_lang}).")

    if isinstance(pace, bool) or not isinstance(pace, (int, float)) or not math.isfinite(pace):
        raise ValueError("pace must be a finite number between 0.5 and 2.0.")
    clean_pace = round(float(pace), 2)
    if not (0.5 <= clean_pace <= 2.0):
        raise ValueError("pace must be between 0.5 and 2.0.")

    t0 = time.perf_counter()
    active_voice_id = (settings.sarvam_cloned_voice_id if voice_id is None else voice_id).strip()
    if active_voice_id and not _VOICE_ID_RE.match(active_voice_id):
        logger.warning("Ignoring invalid cloned voice_id format; using bulbul:v3.")
        active_voice_id = ""
    if active_voice_id and len(normalized) <= MAX_CLONE_TEXT_CHARS:
        clone_key = make_tts_cache_key(
            normalized,
            language_code=clean_lang,
            output_audio_codec=codec,
            voice_id=active_voice_id,
        )
        clone_hit = await run_in_threadpool(db.get, TTSCache, clone_key)
        if clone_hit is not None:
            ms = round((time.perf_counter() - t0) * 1000, 1)
            return {
                "audio_base64": base64.b64encode(clone_hit.audio_bytes).decode("ascii"),
                "codec": clone_hit.codec,
                "cached": True,
                "latency_ms": ms,
                "normalized_text": normalized,
                "voice_source": "cloned",
            }
        try:
            clone_resp = await sarvam_request(
                "POST",
                f"{settings.sarvam_base_url}/voices/clone",
                timeout_s=settings.tts_timeout_s,
                json_body={
                    "voice_id": active_voice_id,
                    "text": normalized,
                    "language_code": clean_lang,
                },
                transport=transport,
            )
            ms = round((time.perf_counter() - t0) * 1000, 1)
            audio_b64, audio_bytes = await _extract_and_validate_wav(clone_resp, source_label="Voice Clone")
            existing_b64 = await run_in_threadpool(_store_tts_cache, db, clone_key, audio_bytes, codec)
            if existing_b64 is not None:
                return {
                    "audio_base64": existing_b64,
                    "codec": codec,
                    "cached": True,
                    "latency_ms": ms,
                    "normalized_text": normalized,
                    "voice_source": "cloned",
                }
            return {
                "audio_base64": audio_b64,
                "codec": codec,
                "cached": False,
                "latency_ms": ms,
                "normalized_text": normalized,
                "voice_source": "cloned",
            }
        except SarvamAuthError:
            raise
        except (SarvamRequestError, SarvamUnavailableError, SarvamRateLimitError) as exc:
            logger.warning("Cloned voice synthesis failed (%s); falling back to bulbul:v3.", type(exc).__name__)

    cache_key = make_tts_cache_key(
        normalized,
        model=clean_model,
        speaker=clean_speaker,
        language_code=clean_lang,
        pace=clean_pace,
        output_audio_codec=codec,
    )
    hit = await run_in_threadpool(db.get, TTSCache, cache_key)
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
        "language_code": clean_lang,
        "model": clean_model,
        "speaker": clean_speaker,
        "pace": clean_pace,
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
    audio_b64, audio_bytes = await _extract_and_validate_wav(resp, source_label="TTS")

    existing_b64 = await run_in_threadpool(_store_tts_cache, db, cache_key, audio_bytes, codec)
    if existing_b64 is not None:
        return {
            "audio_base64": existing_b64,
            "codec": codec,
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
