# RIPPLE — Technical Requirements Document (TRD)

- **Version:** `1.0.0`
- **Last Updated:** `2026-12-25`
- **Status:** `READY FOR PROTOTYPE`
- **Related Docs:** [PRD.md](PRD.md) · [SPECS.md](SPECS.md) · [DESIGN.md](DESIGN.md) · [WORKFLOW.md](WORKFLOW.md) · [SARVAM_SPIKE_REPORT.md](SARVAM_SPIKE_REPORT.md)

---

## 1. Exact Stack & Runtime Targets

| Layer | Technology | Target Version / Notes |
| :--- | :--- | :--- |
| Backend Runtime | Python | `3.11+` (verified local: `3.11.5`) |
| Backend Framework | FastAPI + Uvicorn | `fastapi>=0.115`, `uvicorn[standard]>=0.30` |
| Validation & Config | Pydantic v2 | Verified local: `2.12.5` (`extra="forbid"` on LLM schemas) |
| HTTP Client | `httpx` (async) | Verified local: `0.28.1` |
| Database / ORM | SQLite + SQLAlchemy 2.x | Single file `ripple.db` (WAL mode recommended); reset-and-seed script |
| Fuzzy Matching | `rapidfuzz` | `>=3.9` (offline sub-2ms alias matching) |
| Testing | `pytest` + `pytest-asyncio` | Determinism, nutrition math, safety, API contract tests |
| Frontend | React + TypeScript + Vite | Node `20+`, React `18+`, TypeScript `5+`, Vite `5+` |
| Styling / Icons | Tailwind CSS + `lucide-react` | Responsive PWA-style mobile-first layout |
| Package Manager | `uv` (Python) + `npm` (JS) | Verified local: `uv 0.9.26` |
| Deployment | Single HTTPS host (Render / Railway / Fly.io) | Backend serves API + built Vite `dist/` static assets (single origin, zero CORS complexity in prod) |

---

## 2. Repository Layout (Prototype Target)

```text
c:\project\RIPPLE\
├── .env                          # gitignored — holds SARVAM_API_KEY
├── .env.example
├── .gitignore
├── backend/
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py               # FastAPI app, static mount, error handlers, /api/health
│   │   ├── core/config.py        # Settings loader (env vars, timeouts, Sarvam circuit breaker state)
│   │   ├── db/
│   │   │   ├── models.py         # 12 SQLAlchemy 2.0 ORM tables
│   │   │   ├── session.py        # Engine, SessionLocal, get_db dependency
│   │   │   └── seed.py           # Idempotent reset-and-seed (Arun + 55 foods + 28 exercises)
│   │   ├── data/
│   │   │   ├── foods_seed.json
│   │   │   └── exercises_seed.json
│   │   ├── sarvam/
│   │   │   ├── stt.py            # Saaras v4 POST /speech-to-text
│   │   │   ├── llm.py            # Sarvam 105B Conversations POST /v2/chat/completions
│   │   │   ├── tts.py            # Bulbul v3 POST /text-to-speech + SHA-256 SQLite cache
│   │   │   ├── transliterate.py  # Cached fallback POST /transliterate
│   │   │   └── client.py         # Shared httpx client, retry policy, 402 circuit breaker
│   │   ├── interpret/
│   │   │   ├── schemas.py        # Closed Pydantic extraction & resolved proposal schemas
│   │   │   ├── extraction.py     # Prompt + json_object call + 1 repair retry
│   │   │   └── food_resolver.py  # Normalize -> alias -> split -> RapidFuzz -> cached transliterate
│   │   ├── context/
│   │   │   ├── events.py         # Append-only event helpers
│   │   │   └── snapshot.py       # Deterministic ContextSnapshot + snapshot_hash
│   │   ├── nutrition/
│   │   │   ├── calculator.py     # NULL-safe macro/micro math + mass coverage %
│   │   │   ├── assessment.py     # 7-day completeness + pattern labels + B12/Vit D flags
│   │   │   └── recommendations.py# Budget/diet/allergen/nutrient meal scorer
│   │   ├── exercise/
│   │   │   ├── readiness.py      # Green / Amber / Red heuristic
│   │   │   ├── safety.py         # Pain risk-tag exclusion + beginner bounds
│   │   │   └── planner.py        # Compound-first, direct/indirect sets, time fit, supersets, S(e)
│   │   ├── planner/
│   │   │   ├── rules.py          # Named constants + R1–R10 rule evaluators + Trace
│   │   │   ├── ripple.py         # Pure plan_day(snapshot, previous_plan) -> PlanResult + Diff
│   │   │   └── templates.py      # Deterministic EN/TA explanation strings + tts_text_normalizer
│   │   └── api/
│   │       └── routes.py         # All REST endpoints under /api
│   └── tests/
│       ├── test_nutrition.py
│       ├── test_exercise_safety.py
│       ├── test_ripple_determinism.py
│       └── test_food_resolver.py
├── frontend/
│   ├── package.json
│   ├── index.html
│   └── src/
│       ├── types/api.ts          # Mirrors Pydantic response contracts
│       ├── services/api.ts       # Typed fetch wrapper for /api/*
│       ├── components/           # MicBar, ConfirmCard, PlanDiff, WhyPanel, ReadinessBadge, NutritionCard
│       ├── pages/                # LivingPlan, Nutrition, Train, Progress, Settings
│       └── App.tsx
└── scripts/
    ├── sarvam_smoke_test.py      # Already created & verified
    ├── sarvam_ab_test.py         # Already created & verified
    └── eval_tanglish.py          # Day 4: 15–20 real utterance benchmark
```

---

## 3. SQLite Schema (12 Core Tables — Exact DDL Spec)

| # | Table | Columns (PK / FK / Nullability) |
| :--- | :--- | :--- |
| 1 | `users` | `id TEXT PK`, `label TEXT NOT NULL`, `is_synthetic INTEGER NOT NULL DEFAULT 0`, `created_at TEXT NOT NULL` |
| 2 | `profiles` | `user_id TEXT PK FK(users.id) ON DELETE CASCADE`, `age INTEGER`, `height_cm REAL`, `weight_kg REAL`, `goal TEXT NOT NULL`, `diet_type TEXT NOT NULL`, `allergens_json TEXT NOT NULL DEFAULT '[]'`, `experience_level TEXT NOT NULL DEFAULT 'beginner'`, `standing_constraints_json TEXT NOT NULL DEFAULT '{}'`, `consent_sarvam_at TEXT NULL` |
| 3 | `events` | `id TEXT PK`, `user_id TEXT NOT NULL FK(users.id) ON DELETE CASCADE`, `event_type TEXT NOT NULL` (`meal_logged`/`workout_logged`/`readiness_reported`/`constraint_set`/`feedback_given`/`safety_flag_raised`), `payload_json TEXT NOT NULL`, `provenance TEXT NOT NULL` (`user_stated`/`system_inferred`/`default`), `occurred_at TEXT NOT NULL`, `created_at TEXT NOT NULL`. Index: `(user_id, event_type, occurred_at)` |
| 4 | `foods` | `id TEXT PK`, `name TEXT NOT NULL`, `category TEXT NOT NULL`, `diet_tags_json TEXT NOT NULL`, `serving_unit TEXT NOT NULL`, `grams_per_unit REAL NOT NULL`, `approx_price_inr REAL NOT NULL`, `price_source TEXT NOT NULL DEFAULT 'manual_estimate'`, `source_name TEXT NOT NULL`, `source_version TEXT NOT NULL` |
| 5 | `food_aliases` | `id INTEGER PK AUTOINCREMENT`, `food_id TEXT NOT NULL FK(foods.id) ON DELETE CASCADE`, `alias_normalized TEXT NOT NULL`, `script TEXT NOT NULL` (`latn`/`taml`/`mixed`), `source TEXT NOT NULL`. Index: `(alias_normalized)` |
| 6 | `food_nutrients` | `food_id TEXT FK(foods.id) ON DELETE CASCADE`, `nutrient_code TEXT NOT NULL`, `per_100g REAL NULL` (**MUST be nullable**), `source_name TEXT NOT NULL`, `source_version TEXT NOT NULL`. PK: `(food_id, nutrient_code)` |
| 7 | `day_status` | `user_id TEXT FK(users.id) ON DELETE CASCADE`, `date TEXT NOT NULL` (`YYYY-MM-DD`), `is_complete INTEGER NOT NULL DEFAULT 0`, `marked_by TEXT NOT NULL` (`user`/`seed`). PK: `(user_id, date)` |
| 8 | `exercises` | `id TEXT PK`, `name TEXT NOT NULL`, `primary_muscles_json TEXT NOT NULL`, `secondary_muscles_json TEXT NOT NULL`, `direct_ratio REAL NOT NULL DEFAULT 1.0`, `movement_pattern TEXT NOT NULL`, `equipment_json TEXT NOT NULL`, `is_compound INTEGER NOT NULL`, `difficulty TEXT NOT NULL`, `risk_tags_json TEXT NOT NULL`, `home_suitable INTEGER NOT NULL`, `substitution_group TEXT NOT NULL`, `setup_min REAL NOT NULL`, `work_min_per_set REAL NOT NULL`, `rest_sec INTEGER NOT NULL`, `cues TEXT NOT NULL` |
| 9 | `interpretations` | `id TEXT PK`, `user_id TEXT NOT NULL FK(users.id) ON DELETE CASCADE`, `raw_text TEXT NOT NULL`, `proposal_json TEXT NOT NULL`, `resolved_json TEXT NOT NULL`, `status TEXT NOT NULL` (`pending`/`confirmed`/`discarded`/`failed`), `latency_ms REAL NULL`, `created_at TEXT NOT NULL` |
| 10 | `plans` | `id TEXT PK`, `user_id TEXT NOT NULL FK(users.id) ON DELETE CASCADE`, `date TEXT NOT NULL`, `snapshot_hash TEXT NOT NULL`, `rules_version TEXT NOT NULL`, `previous_plan_id TEXT NULL`, `snapshot_json TEXT NOT NULL`, `plan_json TEXT NOT NULL`, `diff_json TEXT NOT NULL`, `trace_json TEXT NOT NULL`, `created_at TEXT NOT NULL`. Index: `(user_id, date, created_at)` |
| 11 | `recommendation_feedback` | `id TEXT PK`, `user_id TEXT NOT NULL FK(users.id) ON DELETE CASCADE`, `plan_id TEXT NOT NULL FK(plans.id) ON DELETE CASCADE`, `target_type TEXT NOT NULL` (`meal`/`exercise`/`plan`), `target_id TEXT NOT NULL`, `action TEXT NOT NULL` (`accept`/`reject`/`swap`), `reason TEXT NULL`, `created_at TEXT NOT NULL` |
| 12 | `tts_cache` | `cache_key TEXT PK` (SHA-256 of `model|speaker|language_code|pace|normalized_text`), `audio_bytes BLOB NOT NULL`, `codec TEXT NOT NULL`, `created_at TEXT NOT NULL` |

*(Plus optional in-memory or SQLite-backed dict for transliteration cache: `translit_cache` or simple JSON cache file — keep zero extra migration complexity.)*

---

## 4. REST API Contract (`/api/*`)

| Method & Path | Request | Response (`200 OK`) | Error Cases |
| :--- | :--- | :--- | :--- |
| `GET /api/health` | — | `{ status: "ok", sarvam_mode: "live"|"degraded_manual" }` | — |
| `POST /api/session/demo` | `{}` | `{ user_id, profile, is_synthetic: true }` | — |
| `GET /api/me/profile` | `X-User-Id` header | `ProfileDTO` | `404` |
| `PUT /api/me/profile` | `ProfileUpdateDTO` | `ProfileDTO` | `422` |
| `POST /api/consent` | `{ accepted: true }` | `{ consent_sarvam_at }` | `400` |
| `DELETE /api/me` | `X-User-Id` header | `{ deleted: true }` | `404` |
| `POST /api/voice/transcribe` | `multipart/form-data`: `file` (≤10 MB, ≤29 s), `language_code` (opt) | `{ transcript, language_code, language_probability, latency_ms }` | `403` no consent; `400`/`413` bad/long audio; `402` quota circuit break; `503` upstream |
| `POST /api/interpret` | `{ text: str }` | `{ interpretation_id, raw_text, proposal, resolved_meals, resolved_constraints, needs_clarification, latency_ms }` | `403` no consent; `402`/`503` fallback flag `{ fallback: "manual" }` |
| `POST /api/interpret/{id}/confirm` | `{ edited_proposal }` | `{ events_created, plan, previous_plan, diff, trace }` | `404`; `409` already confirmed; `422` invalid edits |
| `GET /api/foods/search?q=` | Query `q` (min 1 char) | `list[FoodDTO]` | — |
| `POST /api/meals` | `{ slot, items: [{ food_id, qty, unit }], occurred_at? }` | `{ event_id, nutrition_day }` | `404` food_id |
| `POST /api/day/complete` | `{ date, is_complete }` | `{ date, is_complete }` | — |
| `GET /api/nutrition/day?date=` | Query `date` | `{ lower_bounds, coverage_pct, total_mass_g, is_complete, non_assessable: ["vit_b12_mcg", "vit_d_mcg"] }` | — |
| `GET /api/nutrition/assessment` | Query `days=7` | `{ complete_days, patterns: dict[code, PatternDTO] }` | — |
| `POST /api/readiness` | `{ sleep_hours, fatigue, soreness[], pain[] }` | `{ event_id, readiness, plan, diff, trace }` | `422` |
| `GET /api/plan/today` | `X-User-Id` | `{ plan, previous_plan, diff, trace, snapshot_hash, rules_version }` | — |
| `POST /api/plan/replan` | `{ overrides? }` | `{ plan, previous_plan, diff, trace, snapshot_hash }` | — |
| `GET /api/plan/{id}/trace` | Path `id` | `{ trace, snapshot_hash, rules_version }` | `404` |
| `POST /api/workouts/{plan_id}/sets` | `{ exercise_id, set_num, reps, weight_kg?, rir?, completed }` | `{ event_id }` | `422` |
| `POST /api/feedback` | `{ plan_id, target_type, target_id, action, reason? }` | `{ id }` | `422` |
| `GET /api/progress/week` | `X-User-Id` | `{ workouts_completed, complete_food_days, feedback_summary }` | — |
| `POST /api/tts` | `{ text, language_code?: "ta-IN", speaker?: "ratan" }` | `{ audio_base64, codec: "wav", cached: bool, latency_ms }` | `400` >2,500 chars; `403` no consent; `503` degraded |

---

## 5. Live-Verified Sarvam Gateway Requirements (2026-12-24)

| API | Endpoint | Verified Contract Rule | Timeout | Observed Latency |
| :--- | :--- | :--- | :--- | :--- |
| **STT** | `POST https://api.sarvam.ai/speech-to-text` | `model="saaras:v4"`, `mode="codemix"`, `language_code="unknown"`, **`keyterms` MUST be `json.dumps([...])`** (repeated keys return `400`). >30 s returns `400 invalid_request_error`. | 5s conn / 15s read | `2,651.6 ms` (WAV round-trip) |
| **LLM** | `POST https://api.sarvam.ai/v2/chat/completions` | `model="sarvam-105b-conversations"`, `temperature=0.0`, `max_tokens=512`, **`response_format={"type":"json_object"}` + schema + 2 Tanglish few-shots** *(avoid `json_schema strict=False` — stalled 3/10)*. | 5s conn / 12s read | **p50 `324.5 ms`** (10/10 Pydantic pass) |
| **TTS** | `POST https://api.sarvam.ai/text-to-speech` | `model="bulbul:v3"`, `speaker="ratan"` or `"ishita"`, `language_code="ta-IN"` (both `language_code` and `target_language_code` returned `200`), `output_audio_codec="wav"`, `pace=1.0`, max `2,500` chars. | 5s conn / 10s read | `1,284–2,423 ms` |
| **Transliterate** | `POST https://api.sarvam.ai/transliterate` | `source_language_code="ta-IN"`, `target_language_code="en-IN"`, max `1,000` chars. Output is phonetic (`Itali`, `Champaar`), so **always pass through RapidFuzz**. | 3s conn / 5s read | `589–831 ms` |

**Auth header for all 4 APIs:** `api-subscription-key: <SARVAM_API_KEY>` (never log, never expose to client).  
**Retry & Circuit Breaker Policy:**
- `402 insufficient_quota_error` → Set in-memory circuit breaker (`sarvam_mode = "degraded_manual"`) for 10 min; return clean fallback flag without retrying.
- `429` / `502` / `503` → **1 retry** after `1.0s + uniform(0, 0.5s)` jitter; then degrade gracefully.
- `400` / `413` / `422` → Zero retries; surface actionable message.

---

## 6. Environment Variables (`.env`)

```bash
SARVAM_API_KEY=                   # Required for live AI features; blank triggers manual-only mode
DATABASE_URL=sqlite:///./ripple.db
RIPPLE_ENV=development            # development | production
RIPPLE_ENABLE_FFMPEG=false        # Flip true ONLY if live Chrome .webm / iOS .mp4 uploads fail
RIPPLE_MAX_AUDIO_BYTES=10485760   # 10 MB upload guard
```
