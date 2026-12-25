"""Standalone live verification smoke test for Sarvam AI APIs (RIPPLE Pre-Day 1).

NOTE: Pre-Day 1 standalone smoke test. Its local `RippleExtractionProposal` copy is
intentionally minimal; canonical production schema & bounds live in
`backend/app/interpret/schemas.py`.

Usage:
    python scripts/sarvam_smoke_test.py
    python scripts/sarvam_smoke_test.py --audio scripts/audio/sample.webm scripts/audio/sample.mp4

Reads SARVAM_API_KEY from environment or project-root .env. NEVER prints or logs the key.
Outputs summary JSON and generated TTS .wav files into scripts/smoke_out/ (gitignored).
"""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import sys
import time
from pathlib import Path
from typing import Any, Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

ROOT_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT_DIR / "scripts" / "smoke_out"
AUDIO_DIR = ROOT_DIR / "scripts" / "audio"

SARVAM_BASE_URL = "https://api.sarvam.ai"
SARVAM_V2_BASE_URL = "https://api.sarvam.ai/v2"

# 10 benchmark utterances from SARVAM_SPIKE_REPORT.md
BENCHMARK_UTTERANCES: list[str] = [
    "Morning moonu idli sambar, lunch rice dal curd.",
    "நேத்து chest workout பண்ணேன். இன்னைக்கு 30 minutes தான் இருக்கு.",
    "Dinner-க்கு 70 rupees தான் இருக்கு.",
    "Gym close ஆயிடுச்சு, home-la dumbbells மட்டும் இருக்கு.",
    "Slept only 5 hours, legs romba sore.",
    "My right shoulder hurts when I press overhead.",
    "Two chapati and paneer butter masala for lunch, one glass milk.",
    "இன்னைக்கு workout skip பண்ணிட்டேன்.",
    "Had some biryani.",
    "Make it 20 minutes and no gym today, budget 50 rupees.",
]

RIPPLE_KEYTERMS = ["idli", "sambar", "dosa", "paneer", "chapati", "curd", "dumbbells", "biryani"]

TRANSLITERATE_WORDS = ["இட்லி", "தோசை", "சாம்பார்"]

TTS_SAMPLE_TEXT = "₹62 dinner budget, 28 minutes workout"
TTS_TAMIL_SAMPLE = "உங்க dinner budget ₹62. இன்னைக்கு workout 28 minutes."


# --- Closed Pydantic v2 Schema matching RIPPLE_ARCHITECTURE.md ---

class MealItemProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name_as_said: str
    qty: float | None = None
    unit: str | None = None
    slot: str | None = None


class ConstraintProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["time_min", "budget_inr", "gym_ok", "equipment"]
    value: Any = None
    scope: Literal["today", "this_week", "standing"] = "today"
    applies_to: str | None = None


class SorenessItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    region: str
    level: int = Field(ge=0, le=10)


class PainItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    region: str


class ReadinessProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sleep_hours: float | None = None
    fatigue: int | None = Field(default=None, ge=0, le=10)
    soreness: list[SorenessItem] = Field(default_factory=list)
    pain: list[PainItem] = Field(default_factory=list)


class WorkoutReference(BaseModel):
    model_config = ConfigDict(extra="forbid")
    muscle: str | None = None
    when: str | None = None


class RippleExtractionProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intents: list[Literal["log_meal", "set_constraint", "report_readiness", "ask_plan"]] = Field(
        default_factory=list
    )
    meal_items: list[MealItemProposal] = Field(default_factory=list)
    constraints: list[ConstraintProposal] = Field(default_factory=list)
    readiness: ReadinessProposal = Field(default_factory=ReadinessProposal)
    workout_reference: WorkoutReference = Field(default_factory=WorkoutReference)
    needs_clarification: list[str] = Field(default_factory=list)


SYSTEM_PROMPT = (
    "You extract structured fitness/nutrition updates from Tamil, English, or code-mixed Tanglish user text.\n"
    "Rules:\n"
    "1. Extract ONLY what was explicitly said. Use null for unknown values.\n"
    "2. Never invent quantities or units. If a food quantity is vague (e.g., 'some biryani'), set qty=null and add a question to needs_clarification.\n"
    "3. Parse Tamil and Tanglish number words (e.g., 'moonu'/'மூணு' = 3, 'rendu'/'ரெண்டு' = 2).\n"
    "4. Keep food names as said (e.g., 'idli', 'idli sambar', 'chapati'). Never output food IDs or nutrition values.\n"
    "5. Treat pain/injury or ambiguous pain-vs-soreness as readiness.pain (not soreness).\n"
    "6. Return ONLY valid JSON matching the schema."
)


def load_dotenv_key() -> str:
    key = os.environ.get("SARVAM_API_KEY", "").strip()
    if key:
        return key
    env_path = ROOT_DIR / ".env"
    if env_path.exists():
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == "SARVAM_API_KEY":
                val = v.strip().strip('"').strip("'")
                if val:
                    return val
    return ""


def strip_code_fences(text: str) -> str:
    s = text.strip()
    if s.startswith("```"):
        lines = s.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        return "\n".join(lines).strip()
    return s


def test_transliterate(client: httpx.Client, api_key: str) -> list[dict[str, Any]]:
    print("\n=== [1/4] TRANSLITERATE (POST /transliterate) ===")
    results = []
    headers = {"api-subscription-key": api_key, "Content-Type": "application/json"}
    for word in TRANSLITERATE_WORDS:
        payload = {
            "input": word,
            "source_language_code": "ta-IN",
            "target_language_code": "en-IN",
        }
        t0 = time.perf_counter()
        try:
            resp = client.post(f"{SARVAM_BASE_URL}/transliterate", headers=headers, json=payload, timeout=10.0)
            ms = round((time.perf_counter() - t0) * 1000, 1)
            body = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else resp.text[:300]
            print(f"  {word} -> HTTP {resp.status_code} ({ms} ms): {body}")
            results.append({"input": word, "status": resp.status_code, "latency_ms": ms, "response": body})
        except Exception as exc:
            ms = round((time.perf_counter() - t0) * 1000, 1)
            print(f"  {word} -> ERROR ({ms} ms): {exc}")
            results.append({"input": word, "error": str(exc), "latency_ms": ms})
    return results


def test_tts(client: httpx.Client, api_key: str) -> list[dict[str, Any]]:
    print("\n=== [2/4] TTS (POST /text-to-speech, bulbul:v3) ===")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    headers = {"api-subscription-key": api_key, "Content-Type": "application/json"}
    results = []

    cases = [
        ("lang_code_ratan_en_mix", "language_code", "ratan", TTS_SAMPLE_TEXT),
        ("target_lang_ratan_en_mix", "target_language_code", "ratan", TTS_SAMPLE_TEXT),
        ("lang_code_ratan_ta_mix", "language_code", "ratan", TTS_TAMIL_SAMPLE),
        ("lang_code_ishita_ta_mix", "language_code", "ishita", TTS_TAMIL_SAMPLE),
    ]

    for label, lang_field, speaker, text in cases:
        payload: dict[str, Any] = {
            "text": text,
            lang_field: "ta-IN",
            "model": "bulbul:v3",
            "speaker": speaker,
            "pace": 1.0,
            "output_audio_codec": "wav",
            "enable_preprocessing": True,
        }
        t0 = time.perf_counter()
        try:
            resp = client.post(f"{SARVAM_BASE_URL}/text-to-speech", headers=headers, json=payload, timeout=15.0)
            ms = round((time.perf_counter() - t0) * 1000, 1)
            entry: dict[str, Any] = {
                "case": label,
                "lang_field": lang_field,
                "speaker": speaker,
                "text": text,
                "status": resp.status_code,
                "latency_ms": ms,
            }
            if resp.status_code == 200:
                data = resp.json()
                audios = data.get("audios", [])
                entry["response_keys"] = sorted(data.keys())
                entry["request_id"] = data.get("request_id")
                if audios:
                    raw = base64.b64decode(audios[0])
                    out_file = OUT_DIR / f"tts_{label}.wav"
                    out_file.write_bytes(raw)
                    entry["audio_bytes"] = len(raw)
                    entry["saved_to"] = str(out_file.relative_to(ROOT_DIR))
                print(f"  [{label}] HTTP 200 ({ms} ms) | keys={entry['response_keys']} | bytes={entry.get('audio_bytes', 0)}")
            else:
                entry["error_body"] = resp.text[:400]
                print(f"  [{label}] HTTP {resp.status_code} ({ms} ms) | {entry['error_body']}")
            results.append(entry)
        except Exception as exc:
            ms = round((time.perf_counter() - t0) * 1000, 1)
            print(f"  [{label}] ERROR ({ms} ms): {exc}")
            results.append({"case": label, "error": str(exc), "latency_ms": ms})
    return results


def test_llm(client: httpx.Client, api_key: str) -> dict[str, Any]:
    print("\n=== [3/4] LLM (POST /v2/chat/completions, sarvam-105b-conversations) ===")
    headers = {"api-subscription-key": api_key, "Content-Type": "application/json"}
    schema = RippleExtractionProposal.model_json_schema()

    runs = []
    valid_json_count = 0
    pydantic_pass_count = 0
    reasoning_leak_count = 0
    latencies: list[float] = []

    for idx, utterance in enumerate(BENCHMARK_UTTERANCES, start=1):
        payload: dict[str, Any] = {
            "model": "sarvam-105b-conversations",
            "temperature": 0.0,
            "max_tokens": 512,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": utterance},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "ripple_extraction",
                    "strict": False,
                    "schema": schema,
                },
            },
        }
        t0 = time.perf_counter()
        try:
            resp = client.post(f"{SARVAM_V2_BASE_URL}/chat/completions", headers=headers, json=payload, timeout=20.0)
            ms = round((time.perf_counter() - t0) * 1000, 1)
            latencies.append(ms)
            entry: dict[str, Any] = {"id": idx, "utterance": utterance, "status": resp.status_code, "latency_ms": ms}
            if resp.status_code == 200:
                data = resp.json()
                choice = (data.get("choices") or [{}])[0]
                msg = choice.get("message") or {}
                content = msg.get("content") or ""
                reasoning = msg.get("reasoning_content")
                if reasoning:
                    reasoning_leak_count += 1
                    entry["has_reasoning_content"] = True
                entry["raw_content"] = content
                try:
                    parsed = json.loads(strip_code_fences(content))
                    valid_json_count += 1
                    entry["valid_json"] = True
                    try:
                        validated = RippleExtractionProposal.model_validate(parsed)
                        pydantic_pass_count += 1
                        entry["pydantic_pass"] = True
                        entry["parsed"] = validated.model_dump()
                    except ValidationError as ve:
                        entry["pydantic_pass"] = False
                        entry["validation_errors"] = ve.errors()
                except json.JSONDecodeError as je:
                    entry["valid_json"] = False
                    entry["pydantic_pass"] = False
                    entry["json_error"] = str(je)
                print(
                    f"  #{idx:02d} HTTP 200 ({ms} ms) | json={entry.get('valid_json')} "
                    f"| pydantic={entry.get('pydantic_pass')} | reasoning={bool(reasoning)}"
                )
            else:
                entry["error_body"] = resp.text[:400]
                print(f"  #{idx:02d} HTTP {resp.status_code} ({ms} ms) | {entry['error_body']}")
            runs.append(entry)
        except Exception as exc:
            ms = round((time.perf_counter() - t0) * 1000, 1)
            print(f"  #{idx:02d} ERROR ({ms} ms): {exc}")
            runs.append({"id": idx, "utterance": utterance, "error": str(exc), "latency_ms": ms})

    latencies_sorted = sorted(latencies)
    p50 = latencies_sorted[len(latencies_sorted) // 2] if latencies_sorted else None
    summary = {
        "total": len(BENCHMARK_UTTERANCES),
        "valid_json_count": valid_json_count,
        "pydantic_pass_count": pydantic_pass_count,
        "reasoning_leak_count": reasoning_leak_count,
        "p50_latency_ms": p50,
        "runs": runs,
    }
    print(
        f"  SUMMARY: valid_json={valid_json_count}/{len(BENCHMARK_UTTERANCES)}, "
        f"pydantic_pass={pydantic_pass_count}/{len(BENCHMARK_UTTERANCES)}, "
        f"reasoning_leaks={reasoning_leak_count}, p50={p50} ms"
    )
    return summary


def guess_content_type(path: Path) -> str:
    ext = path.suffix.lower()
    mapping = {
        ".webm": "audio/webm",
        ".wav": "audio/wav",
        ".mp4": "audio/mp4",
        ".m4a": "audio/x-m4a",
        ".ogg": "audio/ogg",
        ".mp3": "audio/mpeg",
    }
    if ext in mapping:
        return mapping[ext]
    guessed, _ = mimetypes.guess_type(str(path))
    return guessed or "application/octet-stream"


def test_stt(client: httpx.Client, api_key: str, audio_paths: list[Path]) -> list[dict[str, Any]]:
    print("\n=== [4/4] STT (POST /speech-to-text, saaras:v4, mode=codemix) ===")
    if not audio_paths:
        print("  SKIPPED: No audio files found. Pass --audio <path> or place clips in scripts/audio/.")
        return [{"status": "SKIPPED", "reason": "No audio files provided"}]

    headers = {"api-subscription-key": api_key}
    results = []
    for path in audio_paths:
        if not path.exists():
            print(f"  MISSING: {path}")
            results.append({"file": str(path), "status": "MISSING"})
            continue
        raw = path.read_bytes()
        ctype = guess_content_type(path)
        # Test keyterms as repeated multipart keys vs JSON string on the first file
        for kt_mode in ("none", "json_string", "repeated_keys"):
            multipart_fields: list[tuple[str, Any]] = [
                ("model", (None, "saaras:v4")),
                ("language_code", (None, "unknown")),
                ("mode", (None, "codemix")),
            ]
            if kt_mode == "json_string":
                multipart_fields.append(("keyterms", (None, json.dumps(RIPPLE_KEYTERMS))))
            elif kt_mode == "repeated_keys":
                for term in RIPPLE_KEYTERMS:
                    multipart_fields.append(("keyterms", (None, term)))
            multipart_fields.append(("file", (path.name, raw, ctype)))
            t0 = time.perf_counter()
            try:
                resp = client.post(
                    f"{SARVAM_BASE_URL}/speech-to-text",
                    headers=headers,
                    files=multipart_fields,
                    timeout=30.0,
                )
                ms = round((time.perf_counter() - t0) * 1000, 1)
                entry: dict[str, Any] = {
                    "file": path.name,
                    "content_type": ctype,
                    "size_bytes": len(raw),
                    "keyterms_mode": kt_mode,
                    "status": resp.status_code,
                    "latency_ms": ms,
                }
                if resp.status_code == 200:
                    body = resp.json()
                    entry["response_keys"] = sorted(body.keys())
                    entry["response"] = body
                    print(
                        f"  [{path.name} | kt={kt_mode}] HTTP 200 ({ms} ms) "
                        f"| keys={entry['response_keys']} | lang={body.get('language_code')} "
                        f"| transcript={body.get('transcript')!r}"
                    )
                else:
                    entry["error_body"] = resp.text[:400]
                    print(f"  [{path.name} | kt={kt_mode}] HTTP {resp.status_code} ({ms} ms) | {entry['error_body']}")
                results.append(entry)
            except Exception as exc:
                ms = round((time.perf_counter() - t0) * 1000, 1)
                print(f"  [{path.name} | kt={kt_mode}] ERROR ({ms} ms): {exc}")
                results.append({"file": path.name, "keyterms_mode": kt_mode, "error": str(exc), "latency_ms": ms})
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="RIPPLE Sarvam AI live smoke test")
    parser.add_argument("--audio", nargs="*", help="Paths to .webm/.wav/.mp4/.m4a audio clips")
    args = parser.parse_args()

    api_key = load_dotenv_key()
    if not api_key:
        print("ERROR: SARVAM_API_KEY is not set in environment or .env. Aborting.", file=sys.stderr)
        return 2

    audio_paths: list[Path] = []
    if args.audio:
        audio_paths = [Path(p) for p in args.audio]
    elif AUDIO_DIR.exists():
        audio_paths = sorted(
            p for p in AUDIO_DIR.iterdir() if p.suffix.lower() in {".webm", ".wav", ".mp4", ".m4a", ".ogg", ".mp3"}
        )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with httpx.Client() as client:
        report = {
            "timestamp_epoch": time.time(),
            "transliterate": test_transliterate(client, api_key),
            "tts": test_tts(client, api_key),
            "llm": test_llm(client, api_key),
            "stt": test_stt(client, api_key, audio_paths),
        }

    out_json = OUT_DIR / "results.json"
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved full smoke test output to: {out_json.relative_to(ROOT_DIR)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
