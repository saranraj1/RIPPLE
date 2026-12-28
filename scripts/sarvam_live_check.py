"""Reproducible live smoke check for RIPPLE's Sarvam AI integrations.

Calls each configured live module in backend/app/sarvam/ with a tiny harmless input,
records real ok/status/latency_ms/detail, and saves JSON to:
    scripts/smoke_out/sarvam_live_check.json

Secret hygiene:
- Never prints, logs, or writes SARVAM_API_KEY, tokens, or HTTP headers.
- Skips audio/file/webhook modules cleanly when fixtures or env vars are absent.
"""
from __future__ import annotations

import asyncio
import base64
import io
import json
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
OUT_PATH = ROOT / "scripts" / "smoke_out" / "sarvam_live_check.json"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


async def _run_checks() -> dict[str, Any]:
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.core.config import settings
    from app.db.models import Base
    from app.sarvam.dictate import dictate_audio
    from app.sarvam.doc_ai import parse_document_with_sarvam
    from app.sarvam.llm import chat_json
    from app.sarvam.managed_agent import ask_managed_agent
    from app.sarvam.prism import triage_input_with_prism
    from app.sarvam.stt import transcribe_audio
    from app.sarvam.token_factory import generate_weekly_recap
    from app.sarvam.translate import translate_text
    from app.sarvam.transliterate import transliterate_to_latin
    from app.sarvam.tts import synthesize_speech_cached
    from app.sarvam.voice_agent import get_voice_agent_status

    live_mode = settings.sarvam_mode() == "live"
    results: list[dict[str, Any]] = []

    def record(
        product: str,
        module: str,
        status: str,
        ok: bool,
        latency_ms: float | None,
        detail: str,
    ) -> None:
        results.append(
            {
                "product": product,
                "module": module,
                "status": status,
                "ok": ok,
                "latency_ms": round(latency_ms, 1) if latency_ms is not None else None,
                "detail": detail[:160],
            }
        )

    if not live_mode:
        for prod, mod in [
            ("Sarvam 105B", "sarvam/llm.py"),
            ("Sarvam Prism", "sarvam/prism.py"),
            ("Mayura Translate", "sarvam/translate.py"),
            ("Transliterate", "sarvam/transliterate.py"),
            ("Bulbul v3", "sarvam/tts.py"),
            ("Token Factory", "sarvam/token_factory.py"),
            ("Managed Agent", "sarvam/managed_agent.py"),
        ]:
            record(prod, mod, "skipped", False, None, "skipped (SARVAM_API_KEY not configured)")
    else:
        # 1. Sarvam 105B
        t0 = time.perf_counter()
        try:
            res = await chat_json(
                [
                    {"role": "system", "content": "Return JSON with key ok=true only."},
                    {"role": "user", "content": "Ping"},
                ],
                max_tokens=48,
            )
            lat = res.get("latency_ms", (time.perf_counter() - t0) * 1000)
            ok = bool(res.get("content"))
            record("Sarvam 105B", "sarvam/llm.py", "live" if ok else "empty", ok, lat, "json_object completion received")
        except Exception as exc:
            record("Sarvam 105B", "sarvam/llm.py", "error", False, (time.perf_counter() - t0) * 1000, type(exc).__name__)

        # 2. Sarvam Prism
        t0 = time.perf_counter()
        try:
            res = await triage_input_with_prism("My right shoulder hurts slightly during push-ups.")
            lat = float(res.get("latency_ms") or (time.perf_counter() - t0) * 1000)
            src = res.get("source", "unknown")
            is_live = src in {"prism", "sarvam_prism"}
            record("Sarvam Prism", "sarvam/prism.py", "live" if is_live else "fallback", is_live, lat, f"source={src} pain_risk={res.get('pain_risk')}")
        except Exception as exc:
            record("Sarvam Prism", "sarvam/prism.py", "error", False, (time.perf_counter() - t0) * 1000, type(exc).__name__)

        # 3. Mayura Translate
        t0 = time.perf_counter()
        try:
            translated, was_translated = await translate_text(
                "Take it easy today and rest well.",
                source_language_code="en-IN",
                target_language_code="ta-IN",
            )
            lat = (time.perf_counter() - t0) * 1000
            record(
                "Mayura Translate",
                "sarvam/translate.py",
                "live" if was_translated else "fallback",
                was_translated,
                lat,
                f"was_translated={was_translated} chars={len(translated or '')}",
            )
        except Exception as exc:
            record("Mayura Translate", "sarvam/translate.py", "error", False, (time.perf_counter() - t0) * 1000, type(exc).__name__)

        # 4. Transliterate
        t0 = time.perf_counter()
        try:
            latin = await transliterate_to_latin("இட்லி")
            lat = (time.perf_counter() - t0) * 1000
            ok = bool(latin)
            record("Transliterate", "sarvam/transliterate.py", "live" if ok else "fallback", ok, lat, f"output={latin!r}" if ok else "returned None")
        except Exception as exc:
            record("Transliterate", "sarvam/transliterate.py", "error", False, (time.perf_counter() - t0) * 1000, type(exc).__name__)

        # 5. Bulbul v3 (uses isolated temp SQLite DB so local user DB is untouched)
        tts_wav_bytes: bytes | None = None
        t0 = time.perf_counter()
        try:
            with tempfile.TemporaryDirectory() as td:
                engine = create_engine(f"sqlite:///{Path(td) / 'tts_check.db'}", connect_args={"check_same_thread": False})
                Base.metadata.create_all(engine)
                sess = sessionmaker(bind=engine)()
                try:
                    tts_res = await synthesize_speech_cached(
                        sess,
                        "Good job today.",
                        language_code="en-IN",
                    )
                    lat = (time.perf_counter() - t0) * 1000
                    audio_b64 = tts_res.get("audio_base64") or ""
                    audio_len = len(audio_b64)
                    if audio_b64:
                        tts_wav_bytes = base64.b64decode(audio_b64)
                    record(
                        "Bulbul v3",
                        "sarvam/tts.py",
                        "live" if audio_len > 0 else "empty",
                        audio_len > 0,
                        lat,
                        f"cached={tts_res.get('cached')} b64_chars={audio_len}",
                    )
                finally:
                    sess.close()
                    engine.dispose()
        except Exception as exc:
            record("Bulbul v3", "sarvam/tts.py", "error", False, (time.perf_counter() - t0) * 1000, type(exc).__name__)

        # 6. Saaras v4 (reuses fresh Bulbul v3 WAV bytes in memory — zero repo bloat)
        if not tts_wav_bytes:
            record("Saaras v4", "sarvam/stt.py", "skipped", False, None, "skipped (no TTS WAV fixture)")
        else:
            t0 = time.perf_counter()
            try:
                stt_res = await transcribe_audio(
                    tts_wav_bytes,
                    filename="check.wav",
                    content_type="audio/wav",
                    language_code="en-IN",
                    mode="codemix",
                )
                lat = float(stt_res.get("latency_ms") or (time.perf_counter() - t0) * 1000)
                tx = (stt_res.get("transcript") or "").strip()
                record("Saaras v4", "sarvam/stt.py", "live" if tx else "empty", bool(tx), lat, f"transcript={tx!r}")
            except Exception as exc:
                record("Saaras v4", "sarvam/stt.py", "error", False, (time.perf_counter() - t0) * 1000, type(exc).__name__)

        # 7. Dictate (reuses fresh Bulbul v3 WAV bytes in memory)
        if not tts_wav_bytes:
            record("Dictate", "sarvam/dictate.py", "skipped", False, None, "skipped (no TTS WAV fixture)")
        else:
            t0 = time.perf_counter()
            try:
                dic_res = await dictate_audio(
                    tts_wav_bytes,
                    filename="check.wav",
                    content_type="audio/wav",
                    language_code="en-IN",
                    mode="codemix",
                )
                lat = float(dic_res.get("latency_ms") or (time.perf_counter() - t0) * 1000)
                tx = (dic_res.get("text") or dic_res.get("transcript") or "").strip()
                record("Dictate", "sarvam/dictate.py", "live" if tx else "empty", bool(tx), lat, f"text={tx!r}")
            except Exception as exc:
                record("Dictate", "sarvam/dictate.py", "error", False, (time.perf_counter() - t0) * 1000, type(exc).__name__)

        # 8. Document AI (generates a tiny in-memory PNG nutrition label via Pillow if available)
        try:
            from PIL import Image, ImageDraw
            has_pil = True
        except ImportError:
            has_pil = False

        if not has_pil:
            record("Document AI", "sarvam/doc_ai.py", "skipped", False, None, "skipped (Pillow unavailable)")
        else:
            t0 = time.perf_counter()
            try:
                from PIL import ImageFont
                img = Image.new("RGB", (720, 420), (255, 255, 255))
                draw = ImageDraw.Draw(img)
                font = None
                for font_path in (
                    r"C:\Windows\Fonts\arial.ttf",
                    r"C:\Windows\Fonts\segoeui.ttf",
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                ):
                    if Path(font_path).exists():
                        font = ImageFont.truetype(font_path, 30)
                        break
                if font is None:
                    try:
                        font = ImageFont.load_default(size=26)
                    except TypeError:
                        font = ImageFont.load_default()
                lines = [
                    "Nutrition Facts",
                    "Serving Size: 100g",
                    "Energy: 180 kcal",
                    "Protein: 12 g",
                    "Carbohydrates: 20 g",
                    "Fat: 5 g",
                ]
                y = 32
                for line in lines:
                    draw.text((36, y), line, fill=(0, 0, 0), font=font)
                    y += 56
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                doc_res = await parse_document_with_sarvam(
                    buf.getvalue(),
                    filename="label_check.png",
                    content_type="image/png",
                    language_code="en-IN",
                )
                lat = (time.perf_counter() - t0) * 1000
                extracted = (doc_res.get("text") or "").strip()
                record("Document AI", "sarvam/doc_ai.py", "live" if extracted else "empty", bool(extracted), lat, f"chars={len(extracted)}")
            except Exception as exc:
                record("Document AI", "sarvam/doc_ai.py", "error", False, (time.perf_counter() - t0) * 1000, type(exc).__name__)

        # 9. Token Factory
        t0 = time.perf_counter()
        try:
            recap_res = await generate_weekly_recap(
                {
                    "complete_food_days": 4,
                    "window_days": 7,
                    "sets_logged": 8,
                    "plans_generated": 5,
                    "feedback_accept": 2,
                    "feedback_reject": 0,
                }
            )
            lat = float(recap_res.get("latency_ms") or (time.perf_counter() - t0) * 1000)
            src = recap_res.get("source", "unknown")
            record("Token Factory", "sarvam/token_factory.py", "live" if src == "token_factory" else "fallback", src == "token_factory", lat, f"source={src} model={recap_res.get('model')}")
        except Exception as exc:
            record("Token Factory", "sarvam/token_factory.py", "error", False, (time.perf_counter() - t0) * 1000, type(exc).__name__)

        # 10. Managed Agent
        if settings.managed_agent_mode() != "live":
            record("Managed Agent", "sarvam/managed_agent.py", "skipped", False, None, "skipped (not configured)")
        else:
            t0 = time.perf_counter()
            try:
                ma_res = await ask_managed_agent("Is boiled egg a low-cost protein source?")
                lat = float(ma_res.get("latency_ms") or (time.perf_counter() - t0) * 1000)
                ok = bool(ma_res.get("ok"))
                record(
                    "Managed Agent",
                    "sarvam/managed_agent.py",
                    "live" if ok else "fallback",
                    ok,
                    lat,
                    f"mode={ma_res.get('mode')} reply_chars={len(ma_res.get('reply') or '')}",
                )
            except Exception as exc:
                record("Managed Agent", "sarvam/managed_agent.py", "error", False, (time.perf_counter() - t0) * 1000, type(exc).__name__)

    # Voice Agents (Samvaad) stays skipped unless explicitly configured for webhook flow
    va_status = get_voice_agent_status()
    if va_status.get("configured"):
        record("Voice Agents (Samvaad)", "sarvam/voice_agent.py", "skipped", False, None, "skipped (external webhook flow)")
    else:
        record("Voice Agents (Samvaad)", "sarvam/voice_agent.py", "skipped", False, None, "skipped (not configured / webhook flow)")

    live_passed = sum(1 for r in results if r["ok"] and r["status"] == "live")
    skipped = sum(1 for r in results if r["status"] == "skipped")
    return {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "sarvam_mode": settings.sarvam_mode(),
        "summary": {
            "total": len(results),
            "live_passed": live_passed,
            "skipped": skipped,
            "failed_or_fallback": len(results) - live_passed - skipped,
        },
        "checks": results,
    }


def main() -> int:
    payload = asyncio.run(_run_checks())
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"sarvam_mode={payload['sarvam_mode']} | summary={payload['summary']}")
    for c in payload["checks"]:
        lat = f"{c['latency_ms']} ms" if c["latency_ms"] is not None else "-"
        print(f"  [{c['status']:8}] {c['product']:24} {lat:>10}  {c['detail']}")
    print(f"Saved: {OUT_PATH}")
    return 1 if payload["summary"]["failed_or_fallback"] > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
