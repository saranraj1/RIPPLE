"""Targeted live re-test: fixed STT multipart + LLM json_object/strict with schema & few-shot.

NOTE: Historical A/B probe script. Production prompt & schema live in
`backend/app/interpret/extraction.py` and `backend/app/interpret/schemas.py`.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

import httpx
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sarvam_smoke_test as st  # noqa: E402

SCHEMA_STR = """{
  "intents": ["log_meal" | "set_constraint" | "report_readiness" | "ask_plan"],
  "meal_items": [{"name_as_said": string, "qty": number|null, "unit": string|null, "slot": "breakfast"|"lunch"|"dinner"|"snack"|null}],
  "constraints": [{"type": "time_min"|"budget_inr"|"gym_ok"|"equipment", "value": number|boolean|string|null, "scope": "today"|"this_week"|"standing", "applies_to": "breakfast"|"lunch"|"dinner"|"workout"|null}],
  "readiness": {"sleep_hours": number|null, "fatigue": number|null, "soreness": [{"region": string, "level": integer}], "pain": [{"region": string}]},
  "workout_reference": {"muscle": string|null, "when": string|null},
  "needs_clarification": [string]
}"""

IMPROVED_SYSTEM_PROMPT = f"""You extract structured fitness and nutrition data from Tamil, English, or code-mixed Tanglish messages.
Return ONLY a single JSON object matching this exact schema (include every top-level key):
{SCHEMA_STR}

Rules:
- intents: include every intent present ("log_meal", "set_constraint", "report_readiness", "ask_plan").
- meal_items: ONLY actual foods/drinks eaten or mentioned as consumed. Do NOT put "Dinner" or budgets here. Keep name_as_said verbatim. Never invent qty/unit; if vague (e.g. "some biryani"), set qty=null and add a short clarification question to needs_clarification.
- Parse Tamil/Tanglish numbers: moonu/மூணு=3, rendu/ரெண்டு=2, oru/ஒரு=1.
- constraints: time limits -> type="time_min" (integer minutes); money limits -> type="budget_inr" (number rupees, set applies_to if a meal is mentioned); gym closed/no gym -> type="gym_ok", value=false; available gear -> type="equipment", value=string.
- workout_reference: past/today workout mention (e.g. "நேத்து chest workout" -> muscle="chest", when="yesterday"; "workout skip" -> when="today"). Do NOT put past workouts in readiness.pain.
- readiness: sleep_hours as number; clearly stated soreness goes in soreness (level 1-5 default 3 if unstated); injury/pain (like "hurts", "pain") goes in pain. Leave empty arrays [] when not mentioned.
- needs_clarification: empty [] unless something genuinely needs asking (like vague food quantity).

Example 1:
User: "Morning moonu idli sambar, dinner-ku 70 rupees budget."
Output:
{{"intents":["log_meal","set_constraint"],"meal_items":[{{"name_as_said":"idli","qty":3,"unit":null,"slot":"breakfast"}},{{"name_as_said":"sambar","qty":null,"unit":null,"slot":"breakfast"}}],"constraints":[{{"type":"budget_inr","value":70,"scope":"today","applies_to":"dinner"}}],"readiness":{{"sleep_hours":null,"fatigue":null,"soreness":[],"pain":[]}},"workout_reference":{{"muscle":null,"when":null}},"needs_clarification":[]}}

Example 2:
User: "நேத்து legs பண்ணேன். இன்னைக்கு 25 mins தான், gym closed."
Output:
{{"intents":["set_constraint"],"meal_items":[],"constraints":[{{"type":"time_min","value":25,"scope":"today","applies_to":"workout"}},{{"type":"gym_ok","value":false,"scope":"today","applies_to":"workout"}}],"readiness":{{"sleep_hours":null,"fatigue":null,"soreness":[],"pain":[]}},"workout_reference":{{"muscle":"legs","when":"yesterday"}},"needs_clarification":[]}}"""


def run_stt_fixed(client: httpx.Client, api_key: str) -> list[dict[str, Any]]:
    print("\n=== STT FIXED (POST /speech-to-text, saaras:v4, mode=codemix) ===")
    audio_files = sorted(
        p for p in st.AUDIO_DIR.iterdir() if p.suffix.lower() in {".webm", ".wav", ".mp4", ".m4a", ".ogg", ".mp3"}
    ) if st.AUDIO_DIR.exists() else []
    if not audio_files:
        print("  No audio files found.")
        return []
    path = audio_files[0]
    raw = path.read_bytes()
    ctype = st.guess_content_type(path)
    headers = {"api-subscription-key": api_key}
    results = []
    for kt_mode in ("none", "json_string", "repeated_keys"):
        fields: list[tuple[str, Any]] = [
            ("model", (None, "saaras:v4")),
            ("language_code", (None, "unknown")),
            ("mode", (None, "codemix")),
        ]
        if kt_mode == "json_string":
            fields.append(("keyterms", (None, json.dumps(st.RIPPLE_KEYTERMS))))
        elif kt_mode == "repeated_keys":
            for t in st.RIPPLE_KEYTERMS:
                fields.append(("keyterms", (None, t)))
        fields.append(("file", (path.name, raw, ctype)))
        t0 = time.perf_counter()
        resp = client.post(f"{st.SARVAM_BASE_URL}/speech-to-text", headers=headers, files=fields, timeout=30.0)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        body = resp.json() if resp.status_code == 200 else resp.text[:400]
        print(f"  [{path.name} | kt={kt_mode}] HTTP {resp.status_code} ({ms} ms): {body}")
        results.append({"file": path.name, "keyterms_mode": kt_mode, "status": resp.status_code, "latency_ms": ms, "response": body})
    return results


def run_llm_ab(client: httpx.Client, api_key: str) -> dict[str, Any]:
    print("\n=== LLM A/B (sarvam-105b-conversations | json_object + schema + 2-shot) ===")
    headers = {"api-subscription-key": api_key, "Content-Type": "application/json"}
    runs = []
    valid_json = 0
    pydantic_pass = 0
    latencies: list[float] = []
    for idx, utt in enumerate(st.BENCHMARK_UTTERANCES, start=1):
        payload = {
            "model": "sarvam-105b-conversations",
            "temperature": 0.0,
            "max_tokens": 512,
            "messages": [
                {"role": "system", "content": IMPROVED_SYSTEM_PROMPT},
                {"role": "user", "content": utt},
            ],
            "response_format": {"type": "json_object"},
        }
        t0 = time.perf_counter()
        resp = client.post(f"{st.SARVAM_V2_BASE_URL}/chat/completions", headers=headers, json=payload, timeout=20.0)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        latencies.append(ms)
        entry: dict[str, Any] = {"id": idx, "utterance": utt, "status": resp.status_code, "latency_ms": ms}
        if resp.status_code == 200:
            content = ((resp.json().get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            entry["raw_content"] = content
            try:
                parsed = json.loads(st.strip_code_fences(content))
                valid_json += 1
                entry["valid_json"] = True
                try:
                    val = st.RippleExtractionProposal.model_validate(parsed)
                    pydantic_pass += 1
                    entry["pydantic_pass"] = True
                    entry["parsed"] = val.model_dump()
                except ValidationError as ve:
                    entry["pydantic_pass"] = False
                    entry["validation_errors"] = ve.errors()
            except json.JSONDecodeError as je:
                entry["valid_json"] = False
                entry["pydantic_pass"] = False
                entry["json_error"] = str(je)
            print(f"  #{idx:02d} HTTP 200 ({ms} ms) | json={entry['valid_json']} | pydantic={entry['pydantic_pass']} | parsed={entry.get('parsed')}")
        else:
            entry["error_body"] = resp.text[:400]
            print(f"  #{idx:02d} HTTP {resp.status_code} ({ms} ms) | {entry['error_body']}")
        runs.append(entry)
    lat_s = sorted(latencies)
    p50 = lat_s[len(lat_s) // 2] if lat_s else None
    print(f"  SUMMARY: valid_json={valid_json}/10, pydantic_pass={pydantic_pass}/10, p50={p50} ms")
    return {"valid_json": valid_json, "pydantic_pass": pydantic_pass, "p50_latency_ms": p50, "runs": runs}


def main() -> None:
    api_key = st.load_dotenv_key()
    if not api_key:
        raise SystemExit("SARVAM_API_KEY missing")
    with httpx.Client() as client:
        stt_res = run_stt_fixed(client, api_key)
        llm_res = run_llm_ab(client, api_key)
    out = st.OUT_DIR / "ab_results.json"
    out.write_text(json.dumps({"stt": stt_res, "llm_json_object_2shot": llm_res}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved: {out.relative_to(st.ROOT_DIR)}")


if __name__ == "__main__":
    main()
