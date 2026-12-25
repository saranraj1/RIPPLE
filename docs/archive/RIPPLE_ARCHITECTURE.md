# RIPPLE — Technical Architecture & Interface Contract

- **Document:** `RIPPLE_ARCHITECTURE.md`
- **Version:** `1.0.0`
- **Last Updated:** `2026-12-23`
- **Status:** `LOCKED BASELINE` (Sarvam endpoints **LIVE-VERIFIED 2026-12-24** except browser `.webm`/`.mp4` mic uploads and human TTS listening check)
- **Companion Docs:** [RIPPLE_PRODUCT_BASELINE.md](RIPPLE_PRODUCT_BASELINE.md) · [RIPPLE_HACKATHON_EXECUTION_PLAN.md](RIPPLE_HACKATHON_EXECUTION_PLAN.md) · [RIPPLE_SCOPE_AND_RISKS.md](RIPPLE_SCOPE_AND_RISKS.md) · [SARVAM_SPIKE_REPORT.md](SARVAM_SPIKE_REPORT.md)

---

## 1. Stack & Deployment Philosophy (Solo Modular Monolith)

| Layer | Choice | Status |
| :--- | :--- | :--- |
| Frontend | React + TypeScript + Vite + Tailwind CSS (responsive PWA-style web app) | LOCKED |
| Backend | Python + FastAPI + Pydantic v2 | LOCKED |
| Database / ORM | SQLite + SQLAlchemy (single reset-and-seed script; no Alembic required for 5-day MVP) | LOCKED |
| Food Matching | Deterministic normalization + alias table + RapidFuzz + cached Sarvam Transliterate fallback | LOCKED |
| Sarvam Gateway | Server-side only via async `httpx` (no browser CORS calls; key strictly in env `SARVAM_API_KEY`) | LOCKED |
| Testing | `pytest` (unit + planner determinism + safety + extraction eval script) | LOCKED |
| Deployment | Single HTTPS-capable host (Render/Railway/Fly/etc.); Postgres optional only if required | RECOMMENDED |

**Explicitly excluded infrastructure:** Microservices, message queues, distributed orchestration, vector databases, model-serving infra, OpenAPI TS codegen, CI/CD bloat. (Hand-maintained `frontend/src/types/api.ts` mirroring Pydantic schemas is faster for a solo 5-day sprint.)

---

## 2. Module Boundaries

```text
backend/app/
  main.py                 # FastAPI app, CORS, healthcheck, error handlers
  core/config.py          # Env settings (SARVAM_API_KEY, timeouts, db URL)
  db/
    models.py             # SQLAlchemy models (slim ~12-table MVP schema)
    session.py            # SQLite engine + session factory
    seed.py               # Reset & seed: Arun synthetic 7-day history + foods + exercises
  sarvam/
    stt.py                # Saaras v4 POST /speech-to-text (LIVE-VERIFIED WAV/MP3-400; browser .webm/.mp4 pending)
    llm.py                # Sarvam 105B Conversations POST /v2/chat/completions (LIVE-VERIFIED 10/10 json_object + 2-shot)
    tts.py                # Bulbul v3 POST /text-to-speech + SHA-256 cache (LIVE-VERIFIED HTTP 200; ear-check pending)
    transliterate.py      # Cached fallback POST /transliterate (LIVE-VERIFIED 200; phonetic output needs RapidFuzz)
  interpret/
    schemas.py            # Closed Pydantic extraction proposal schema
    extraction.py         # Prompt + json_schema call + 1 repair retry + validation
    food_resolver.py      # Normalize -> alias -> exact -> transliterate cache -> RapidFuzz
  context/
    events.py             # Append-only event storage (6 core event types)
    snapshot.py           # Deterministic ContextSnapshot builder + SHA-256 snapshot_hash
  nutrition/
    calculator.py         # NULL-safe nutrient math, coverage %, lower-bound totals
    assessment.py         # 7-day pattern assessment (honest incomplete-day handling)
    recommendations.py    # Budget/goal/nutrient-filtered meal ranking
  exercise/
    readiness.py          # Green / Amber / Red heuristic + pain flag separation
    planner.py            # Compound-first, direct/indirect sets, time compression, supersets, S(e)
    safety.py             # Pain risk-tag exclusion, beginner caps, progressive bounds
  planner/
    rules.py              # Explicit precedence rules R1–R10 + trace records
    ripple.py             # Deterministic plan_day(snapshot) -> Plan + Diff + Trace
    templates.py          # Deterministic EN/TA explanation strings (TTS input source)
  api/routes.py           # Core REST endpoints
```

---

## 3. End-to-End Data Flow

```text
Browser mic (push-to-talk) or text input
  → POST /api/voice/transcribe      [FastAPI → Saaras v4 STT (mode="codemix")]
  → Editable transcript shown to user
  → POST /api/interpret             [FastAPI → Sarvam 105B Conversations (json_schema)]
  → Pydantic v2 validation (extra="forbid") + food_resolver (with cached Transliterate fallback)
  → Confirmation Card shown to user (never auto-committed)
  → POST /api/interpret/{id}/confirm [User confirms / edits]
  → Append events + rebuild ContextSnapshot (new snapshot_hash)
  → Deterministic Ripple Planner runs (R1–R10) → new Plan + PlanDiff + WhyTrace
  → Living Plan UI renders Diff + Why
  → POST /api/tts (on-click only)   [Cache lookup → Bulbul v3 TTS → base64 audio]
```

**Hard invariant:** Transcription (`/voice/transcribe`), interpretation (`/interpret`), confirmation (`/interpret/{id}/confirm`), and TTS (`/tts`) are **separate HTTP requests**. Never chain STT + LLM + TTS inside one blocking request (protects against 10–30 s free-host timeouts).

---

## 4. Database Schema (Slim MVP — 12 Core Tables)

1. `users` (`id`, `label`, `is_synthetic`, `created_at`)
2. `profiles` (`user_id`, `age`, `height_cm`, `weight_kg`, `goal`, `diet_type`, `allergens_json`, `experience_level`, `standing_constraints_json`, `consent_sarvam_at`)
3. `events` (`id`, `user_id`, `event_type`, `payload_json`, `provenance`, `occurred_at`, `created_at`) — *append-only*
   - Event types: `meal_logged`, `workout_logged`, `readiness_reported`, `constraint_set`, `feedback_given`, `safety_flag_raised`
4. `foods` (`id`, `name`, `category`, `diet_tags_json`, `serving_unit`, `grams_per_unit`, `approx_price_inr`, `price_source`, `source_name`, `source_version`)
5. `food_aliases` (`id`, `food_id`, `alias_normalized`, `script`, `source`)
6. `food_nutrients` (`food_id`, `nutrient_code`, `per_100g` **NULLABLE**, `source_name`, `source_version`)
   - Supported codes: `protein_g`, `carbs_g`, `fat_g`, `fibre_g`, `iron_mg`, `calcium_mg`, `zinc_mg`, `magnesium_mg`, `potassium_mg`, `vit_c_mg`, `vit_a_mcg`, `folate_mcg` (`vit_b12_mcg` and `vit_d_mcg` intentionally flagged non-assessable from food logs).
7. `day_status` (`user_id`, `date`, `is_complete`, `marked_by`)
8. `exercises` (`id`, `name`, `primary_muscles_json`, `secondary_muscles_json`, `direct_ratio`, `movement_pattern`, `equipment_json`, `is_compound`, `difficulty`, `risk_tags_json`, `home_suitable`, `substitution_group`, `setup_min`, `work_min_per_set`, `rest_sec`, `cues`)
9. `interpretations` (`id`, `user_id`, `raw_text`, `proposal_json`, `resolved_json`, `status`, `latency_ms`, `created_at`)
10. `plans` (`id`, `user_id`, `date`, `snapshot_hash`, `rules_version`, `previous_plan_id`, `snapshot_json`, `plan_json`, `diff_json`, `trace_json`, `created_at`)
11. `recommendation_feedback` (`id`, `plan_id`, `target_type`, `target_id`, `action`, `reason`, `created_at`)
12. `tts_cache` (`cache_key` SHA-256, `audio_bytes_or_path`, `codec`, `created_at`)

*Note: Set logs and meal items live cleanly as validated JSON payloads inside `events` for the 5-day MVP (avoiding 6+ extra join tables). Normalize into separate tables only post-hackathon if querying demands it.*

---

## 5. ContextSnapshot & Constraint Precedence

```python
class ContextSnapshot(BaseModel):
    as_of: datetime
    rules_version: str = "1.0.0"
    user: UserFacts                  # goal, diet, allergens, experience
    constraints: EffectiveConstraints # time_min, budget_inr, gym_ok, equipment, meal_budget_scope
    safety_flags: list[SafetyFlag]    # pain regions, active restrictions
    nutrition: NutritionSignals       # today lower-bounds, coverage, 7-day complete-day patterns
    training: TrainingSignals         # last trained per muscle, recent direct/indirect sets
    recovery: ReadinessSignal         # sleep_hours, fatigue, soreness[], pain[], level (green|amber|red)
    provenance: dict[str, Provenance] # source: user_stated | system_inferred | default; timestamp
    snapshot_hash: str                # deterministic SHA-256 of canonical JSON (excluding wall-clock noise)
```

**Constraint Precedence (strict total order):**
1. Safety restrictions (`pain` flags, allergen exclusions)
2. Explicit temporary overrides (`today`)
3. `this_week` constraints
4. Standing preferences (`standing`)
5. Inferred preferences (never silently promoted to confirmed facts)
6. Defaults

---

## 6. Planning Rules (`R1`–`R10`), Precedence & Conflict Resolution

**Execution order (deterministic, pure function `plan_day(snapshot)`):**

| Stage | Rule | Trigger | Effect | Conflict / Interaction Rule |
| :--- | :--- | :--- | :--- | :--- |
| 1 — Safety | **R8** | Pain flag active | Exclude aggravating `risk_tags` exercises; prompt professional guidance (no rehab advice). | **Highest priority.** Overrides R1/R3/R9 and `S(e)` scores. |
| 1 — Data Integrity | **R10** | Incomplete food logging (`<4` complete days or `<80%` coverage) | Suppress `"low intake"` claims; display coverage warning. | **Gates R2 & R7.** Never allow R2/R7 to assert low intake on incomplete logs. |
| 2 — Readiness | **R2** | Poor readiness (`amber`/`red`) ± repeated low recorded energy (only when R10 allows energy claim) | Conservative workout volume (cap sets/intensity) + affordable recovery/energy food priorities. | **Cross-domain rule.** Runs before R1 so volume cut + recovery priority anchor the session. If R10 blocks energy claim, R2 still applies workout conservatism from sleep/fatigue alone. |
| 2 — Equipment | **R3** | Gym unavailable (`gym_ok=False`) | Filter/substitute exercises to `equipment` ∩ `home_suitable`. | Applied before R1 time fitting so duration reflects actual substitutes. |
| 2 — Schedule | **R9** | Missed workout | Reorganize session focus without adding compensatory sets/volume. | Respects R2/R8 caps. |
| 3 — Time Fit | **R1** | `available_time_min < planned_time_min` | Reduce sets within safe floor, drop low-priority accessories, apply basic antagonist supersets if ≤30 min; adjust meal timing only if workout window shifts. | Runs *after* R8/R2/R3/R9. Must never promise a workout longer than `available_time_min`. |
| 4 — Nutrition | **R7** | Repeated low recorded nutrient intake (with R10 passed) | Boost food priority weights for supported nutrients. | Subject to R4 budget ceiling and allergen filter. |
| 4 — Nutrition | **R4** | Tight food budget (`budget_inr`) | Hard-filter / rank affordable food combinations within approximate budget. | Never drops allergen/diet filter; if no combo fits, display honest shortfall instead of silently exceeding budget. |
| 4 — Nutrition | **R5** | Workout scheduled today | Position carb/protein meal suggestions relative to workout window. | Suppressed on rest day (see R6). |
| 4 — Nutrition | **R6** | Rest day | Do not automatically push extra workout calories. | Mutually exclusive with R5. |

*All numeric thresholds (`<4` complete days, `<80%` coverage, `≤30 min` superset trigger, `S(e)` weights) are **EXPERIMENTAL engineering assumptions** — not clinical standards — and must be stored as named constants in `planner/rules.py`.*

---

## 7. Exercise Heuristic `S(e)` (Experimental)

```text
S(e) = [G(e) × M(e) × P(e) × C(e)] / [T(e) + λ · F(e)]
```

- Used **only after** hard filters (`R8` safety, `R3` equipment, allergen/diet analogues) pass.
- `T(e)` = estimated minutes (setup + work + rest); `F(e)` = fatigue score (1–5 heuristic); `λ` = recovery penalty (`green=0.5`, `amber=1.5`, `red=3.0` — tunable constants).
- **Mandatory disclaimer in UI & README:** Engineering ranking heuristic, **not** a validated physiological model.

---

## 8. Sarvam Integration Contracts (All Server-Side)

| Integration | Endpoint | Model / Mode | Timeout | Retry / Fallback | Verification Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **STT** | `POST https://api.sarvam.ai/speech-to-text` | `saaras:v4`, `mode="codemix"`, `language_code="unknown"` or `"ta-IN"`, `keyterms=json.dumps([...])` (≤50 terms; repeated keys return `400`) | 5s conn / 15s read | 1 jittered retry on `429`/`503`; no retry on `400`/`402`/`413`; >30s returns `400 invalid_request_error`; fallback to text input | `VERIFIED LIVE` (WAV 200 / 2.65s; `.webm`/`.mp4` pending) |
| **LLM** | `POST https://api.sarvam.ai/v2/chat/completions` | `sarvam-105b-conversations` (reasoning OFF, 0 leaks), `temperature=0`, `max_tokens=512`, **`response_format={"type":"json_object"}` + schema + 2 Tanglish few-shots** *(preferred over `json_schema strict=False`, which stalled 3/10)* | 5s conn / 12s read | 1 repair retry on invalid JSON/Pydantic failure; fallback to editable manual form | `VERIFIED LIVE` (10/10 pass, p50 324.5 ms) |
| **TTS** | `POST https://api.sarvam.ai/text-to-speech` | `bulbul:v3`, Tamil speaker (`ratan`/`ishita`), `language_code="ta-IN"` (both `language_code` and `target_language_code` accepted), `pace=1.0`, `output_audio_codec="wav"` | 5s conn / 10s read | SHA-256 cache lookup first; on error show text-only Why panel (non-blocking) | `VERIFIED LIVE` (200 / 1.3–2.4s; ear-check pending) |
| **Transliterate** | `POST https://api.sarvam.ai/transliterate` | Tamil → Latin fallback (`ta-IN` → `en-IN`) when alias lookup misses; outputs phonetic (`Itali`, `Champaar`) so **always pass through RapidFuzz** | 3s conn / 5s read | In-memory/SQLite cache; on error skip straight to RapidFuzz + confirmation ambiguity | `VERIFIED LIVE` (200 / 589–831 ms) |

**Closed LLM Extraction Schema (Pydantic v2, `extra="forbid"`):**
- `intents`: list of `"log_meal" | "set_constraint" | "report_readiness" | "ask_plan"`
- `meal_items`: `[{ name_as_said: str, qty: float|None, unit: str|None, slot: str|None }]`
- `constraints`: `[{ type: "time_min"|"budget_inr"|"gym_ok"|"equipment", value: ..., scope: "today"|"this_week"|"standing", applies_to: str|None }]`
- `readiness`: `{ sleep_hours: float|None, fatigue: int|None, soreness: [{region, level}], pain: [{region}] }`
- `workout_reference`: `{ muscle: str|None, when: str|None }`
- `needs_clarification`: `list[str]`
- *Extraction prompt rule:* Never invent quantities, never output food IDs or nutrition values, and treat ambiguous pain/soreness as `pain`.

---

## 9. Privacy, Safety & API Error Rules

- **Consent gate:** Explicit consent checkbox before sending audio/text to Sarvam (stored via `POST /api/consent` with timestamp).
- **Data deletion:** `DELETE /api/me` cascades across `events`, `interpretations`, `plans`, `recommendation_feedback`, `day_status`, and `profiles`.
- **Logging:** Never log `SARVAM_API_KEY` or raw sensitive health transcripts in production logs; log `request_id`, status code, and latency only.
- **Error codes:** `402` → circuit-break Sarvam and show manual-mode banner. `429`/`503` → max 1 retry then fallback. `400`/`413` → non-retryable user message.
- **Audio compatibility:** Test Chrome `.webm` (Opus) and iOS Safari `.mp4` (AAC) live Day 1; keep optional `ffmpeg` remux-to-16kHz-mono-WAV behind config flag only if rejected.
