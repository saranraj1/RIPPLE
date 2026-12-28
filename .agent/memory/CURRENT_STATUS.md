# RIPPLE — Current Status (Single Source of Truth)

- **Last Verified:** `2026-12-29`
- **Release Tag:** `v1.0` (`main` at `10ada2c` + `doc_ai.py` / `ResolvedMealItemRequest` fixes; Hostel Kitchen & pantry mode `0c63752`, STT language forwarding `6baec7b`, full-stack audit remediation `6a7a995`, CI rate-limit isolation `adea181`)
- **UI Theme:** Warm Chalk & Graphite `v4.1`
- **Live Health:** `https://ripple-hj5b.onrender.com/api/health` → `{"status": "ok", "sarvam_mode": "live"}`
- **Architecture:** Solo modular monolith — FastAPI + Pydantic v2 + SQLite (WAL) + React 18 / TypeScript / Vite / Tailwind

---

## Verified Dataset Facts
- **Foods (`backend/app/data/foods_seed.json`):** **83** foods (`0` missing `source_name`, `0` missing `source_version`, **54** `null` nutrient cells honestly preserved as `NULL != 0`).
  - Source: `IFCT_2017_USDA_cooked_est` (`2026.12-mvp`). Prices are approximate and user-overridable per account via `UserFoodPriceOverride`.
- **Exercises (`backend/app/data/exercises_seed.json`):** **46** exercises with offline editorial hero illustrations & public-domain 2-frame pose pairs.

---

## Verified Test & Build Results
| Check | Command | Result |
| :--- | :--- | :--- |
| Backend full suite | `cd backend && .venv\Scripts\pytest.exe -q` | **141 collected / passed, 0 failed** (1 `StarletteDeprecationWarning` on `httpx`/`testclient`) |
| Live Sarvam module check | `cd backend && .venv\Scripts\python.exe ..\scripts\sarvam_live_check.py` | **10 / 11 live passed, 0 failed, 1 skipped** (`Voice Agents` external webhook) |
| Deterministic engine eval | `cd backend && .venv\Scripts\python.exe ..\scripts\eval_ripple_engine.py` | **50 / 50 (100.0%)** in `4.6s` (zero mocks, fresh temp SQLite DB) |
| Frontend TypeScript + Vite build | `cd frontend && npx tsc -b && npm run build` | **Passed** (`0` TS errors, clean `dist/` single-origin bundle) |
| Backend API routes | `backend/app/api/routes/` | Modularized into domain routers (`331d426` / `9fa1f0c`) with `run_in_threadpool` offload for sync DB calls |
| Logging privacy scan | `Select-String logger.\|print(` in `backend/app/` | **Clean** — no API keys, full voice transcripts, or body metrics logged |

---

## Implemented & Tested Features
- **Auth & Security:** Scrypt password hashing, expiring HMAC-SHA256 session tokens (`user_id.exp.sig`, 7-day TTL), `RIPPLE_ENV=production` in `render.yaml` with explicit `RIPPLE_ENABLE_DEMO=true`, per-user/IP rate limits on auth/onboarding/check-in, `ConfigDict(extra="forbid")` on API request models, atomic conditional `UPDATE` on `/interpret/{id}/confirm`, `DELETE /api/me` cascade delete (blocked for shared demo user in production), timing-equalized login.
- **Sarvam AI Modules (9 live-API modules + 1 turn-based orchestrator):**
  1. `stt.py` (`saaras:v4`, `codemix`) — MicBar push-to-talk STT
  2. `llm.py` (`sarvam-105b-conversations`, `json_object` + 2-shot) — proposal & onboarding extraction
  3. `tts.py` (`bulbul:v3`) — SHA-256 SQLite-cached multilingual playback
  4. `translate.py` (`mayura:v1`) — 10 Indian languages (LRU cache, key matches truncated input)
  5. `transliterate.py` — lazy cached Tamil → Latin food-match fallback
  6. `dictate.py` (`/v2/dictate`) — clean vocab-hinted dictation (Onboarding, Coach, Check-In Call)
  7. `doc_ai.py` (`/doc-ai/v1/job/parse`) — mess menu / nutrition label scan (`job_id` validated, 45s deadline)
  8. `prism.py` (`/v2/systemone`, `sarvam-prism`) — advisory `pain_risk` / `intent_domain` / `urgency` triage with finite numeric guards & deterministic fallback
  9. `token_factory.py` (`glm5.3-flash`) — grounded weekly Progress recap brief
  10. `checkin_agent.py` — 3-turn in-app Check-In Call Voice Agent (`readiness` → `safety` → `constraints` → pending `Interpretation` for `ConfirmCard`, zero direct DB mutation)
- **Full-Day Meals & Budget:** Default `₹180/day` (`₹45` breakfast / `₹65` lunch / `₹70` dinner), slot-aware filtering, cross-slot variety, backward-compatible `plan["dinner"]` + `plan["meals"]`, and **Today's Meals** `Breakfast · Lunch · Dinner` card.
- **Nutrition Integrity:** `NULL != 0` enforced across `calculator.py`, `assessment.py`, and `recommendations.py`; `days_with_data` exposed alongside 7-day averages; `NutritionView.tsx` explicitly labels **`Today · X% mass covered`** vs **`7d: Insufficient data / Insufficient logging`**.
- **Deterministic Ripple Engine (`R1`–`R11`):** RED readiness never falls through to compound exercises; `standing` profile defaults outrank `inferred` events; deterministic `ORDER BY Exercise.id`; `NaN`/unknown-diet/negative-time guards; UTC-normalized `occurred_at`.
- **UI & Media Reliability:** `AppErrorBoundary`, `fetchCurrentSession()` (no demo hijack on refresh), `authHeaders()` (`Authorization: Bearer`) on all authenticated requests, microphone unmount/double-click/error cleanup across `MicBar`, `OnboardingModal`, `WorkoutCoachPanel`, and `CheckInCallModal`.
- **Hostel Kitchen & Pantry Mode (`0c63752`):** Dedicated tab (`HostelKitchenModal.tsx`) supporting **`No cooking` / `Kettle only` / `Full kitchen`** + **`No fridge`** filtering, a warm-chalk Mess Slip, and **`Use what I have`** custom pantry recipe builder.
- **Train 50/50 & Sculpted MuscleMap (`1dee6b1`):** Guilt-free **`A → B → C`** rotation (`next_rotation_slot` in `exercise/planner.py`, zero makeup penalty under `R9`), readiness-aware `"Last time"` cues, and an anatomically sculpted SVG `MuscleMap.tsx` (Front & Back, interactive pain flags).
- **Voice STT & Split Language Control (`6baec7b`, `1dee6b1`):** `language_code` forwarding + RMS silence gate + editable STT preview; `uiStrings.ts` (`en-IN`, `ta-IN`, `hi-IN` with clean English fallback for other Indic locales) and separate **`uiLangMode`** (`English UI + native voice` vs `match voice language`).
- **Demo Artifact (local, gitignored):** `demo/ripple-final-demo.mp4` (`1:57.5`, `1920×1072`, `60fps`, `13.46 MB`, Sarvam `bulbul:v3` en-IN narration + real Tamil `bulbul:v3` tab audio), raw recording `demo/cursorful-video-1798440120409.mp4`, and earlier renders preserved on disk.

---

## R1–R11 Rule Precedence Reference
| Priority | Rule | Domain | Trigger → Effect |
| :---: | :--- | :--- | :--- |
| 1 | **R8** | Safety | Active pain flag → exclude risk-tagged exercises (overrides R11 preferences), conservative RED recovery |
| 2 | **R10** | Data Integrity | `< 4` complete food days in 7d → suppress low-intake claims |
| 3 | **R2** | Cross-Domain | AMBER/RED readiness → reduce volume/fatigue load + prioritize protein/calcium recovery dinner |
| 4 | **R3** | Exercise | `gym_ok=false` → swap gym-only moves for home-suitable equivalents |
| 5 | **R9** | Exercise | Missed previous workout → zero compensatory volume |
| 6 | **R11** | Exercise | Preferred exercise filter → honors user picks; transparently explains R8/R2/R3 overrides |
| 7 | **R1** | Exercise | `time_min < 60` (non-RED) → compress sets/accessories (+ antagonist supersets when `<= 30 min`) |
| 8 | **R7** | Nutrition | Supported consistently low intake (`>= 4` complete days) → boost rich foods |
| 9 | **R4** | Nutrition | Budget ceiling / shortfall → filter affordable meal combos honestly |
| 10 | **R5 / R6** | Nutrition | Scheduled workout → recovery dinner timing; Rest/RED day → no automatic extra calories |

---

## Unverified / Deferred External Dependencies
- [x] Live `docker build` + HTTPS deploy on Render (`https://ripple-hj5b.onrender.com/api/health` returning `{"status": "ok", "sarvam_mode": "live"}`)
- [ ] Real device iOS Safari `.mp4` / mobile Chrome `.webm` `MediaRecorder` live voice test
- [ ] Human ear-check of Tamil TTS playback (`bulbul:v3`) across all 10 languages
- [ ] Live `Sarvam Samvaad` PSTN/WhatsApp outbound telephony (intentionally deferred; in-app voice agent covers the workflow without extra credentials)
- [x] Backend `routes.py` modular split into `app/api/routes/` (completed in `331d426` / `9fa1f0c`)
- [x] `run_in_threadpool` offload for sync SQLite calls inside `async def` routes (completed in `331d426` / `9fa1f0c`)
