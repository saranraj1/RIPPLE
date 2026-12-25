# RIPPLE — Full 5-Day Phased Build Plan & Daily Demos

- **Version:** `1.0.0`
- **Last Updated:** `2026-12-25`
- **Sprint Window:** **Dec 25 – Dec 30, 2026** (Sarvam AI Year-End Hackathon — Track 02: *Hit the Gym*)
- **Team:** 1 experienced developer, full-time (solo modular monolith)
- **Prerequisite Status:** **Pre-Day 1 DONE** — git initialized, `.gitignore` verified, live Sarvam API smoke tests passed (2026-12-24), specs locked in [PRD.md](PRD.md), [TRD.md](TRD.md), [SPECS.md](SPECS.md), [DESIGN.md](DESIGN.md), [WORKFLOW.md](WORKFLOW.md).

> **Golden Rule:** Every day ends with a **working, click-through demo** committed locally on `main` (feeding the Hackathon Build Streak: 3 pts/day × 5 days = 15 pts). Never end a day with half-wired modules.

---

## Timeline Overview

```text
Dec 25  Day 1 — Phase 1: Foundation & Voice-to-Confirm Slice   → Demo 1: Speak/Type Tanglish → Confirm → Event Saved
Dec 26  Day 2 — Phase 2: Honest Nutrition Engine               → Demo 2: Log Indian Meals → Coverage % + B12 Honesty
Dec 27  Day 3 — Phase 3: Exercise + Cross-Domain Ripple Engine → Demo 3: 1 Update → Live Workout + Dinner Diff + Trace
Dec 28  Day 4 — Phase 4: Living Plan UI, Bulbul TTS & Evals    → Demo 4: Full Voice-In → Diff → Tamil Voice-Out on Mobile
Dec 29–30 Day 5 — Phase 5: Freeze, Hardening, Video & Ship     → Demo 5: Final Live HTTPS App + 3-Min Demo Video + Submit
```

---

## Day 1 (Phase 1) — Foundation, Sarvam Gateway & First Working Slice

**Goal:** End-to-end skeleton running locally (and deployed to HTTPS if host is ready): `User → Consent → Voice/Text → Transcript → Validated Proposal → Confirm → SQLite Event`.

### Deliverables (Exact Files)
- `backend/pyproject.toml`, `backend/app/main.py`, `backend/app/core/config.py`
- `backend/app/db/models.py` (all 12 tables from [TRD.md](TRD.md)), `session.py` (SQLite WAL), `seed.py` (Arun synthetic profile)
- `backend/app/sarvam/client.py` (timeouts `15s/12s/10s/5s`, `402` circuit breaker, 1 retry on `429`/`503`)
- `backend/app/sarvam/stt.py` (`saaras:v4`, `mode="codemix"`, `keyterms=json.dumps([...])`)
- `backend/app/sarvam/llm.py` (`sarvam-105b-conversations`, `json_object` + schema + 2-shot + `"one item per food"` fix)
- `backend/app/interpret/schemas.py` & `extraction.py` (Pydantic v2 `extra="forbid"` + 1 repair retry)
- `backend/app/context/events.py` & `snapshot.py` (v0 `ContextSnapshot` + `snapshot_hash`)
- Routes: `/api/health`, `/api/session/demo`, `/api/consent`, `DELETE /api/me`, `/api/voice/transcribe`, `/api/interpret`, `/api/interpret/{id}/confirm`
- `frontend/`: React + TS + Vite + Tailwind + `Noto Sans Tamil` with `ConsentModal`, `MicBar` (record `≤29s` + text + 3 sample chips), `ConfirmCard`, minimal `LivingPlan` showing saved events
- `backend/tests/test_day1_slice.py`

### Day 1 Working Demo (~60 seconds)
1. Click **Start Demo (Arun)** → consent modal pops up (unchecked by default).
2. Accept consent → tap a Tanglish chip or speak `"Morning moonu idli sambar, dinner-க்கு 70 rupees தான்"`.
3. See editable transcript → click **Parse** → `ConfirmCard` displays extracted meal + `budget_inr: 70`.
4. Click **Confirm** → event saved to SQLite and visible in event list across page refresh.
5. Toggle Settings → **Delete My Data** wipes Arun's events cleanly.

### Strict Acceptance Criteria (Pass / Fail)
- [ ] `GET /api/health` returns `{"status":"ok","sarvam_mode":"live"}` with `.env` key present (and `"degraded_manual"` if blank).
- [ ] Calling `/api/voice/transcribe` or `/api/interpret` **before** consent returns `HTTP 403`.
- [ ] Calling `/api/interpret` returns strictly validated Pydantic JSON; malformed output never mutates `events`.
- [ ] Confirming `/api/interpret/{id}/confirm` twice returns `HTTP 409` (idempotent guard).
- [ ] `DELETE /api/me` cascades cleanly (0 rows left in `events`, `interpretations`, `profiles`).
- [ ] `pytest backend/tests/test_day1_slice.py` exits `0`.
- [ ] Git check: `git diff --cached` contains zero `SARVAM_API_KEY` values; commit tagged `day1-demo`.

**Fallback if behind (>2h):** Defer HTTPS deployment to Day 2 morning; keep Day 1 demo solid on localhost.

---

## Day 2 (Phase 2) — Honest Nutrition Intelligence

**Goal:** Real Indian food logging, deterministic food resolution (with cached `/transliterate` fallback), NULL-safe nutrient math, coverage %, 7-day pattern honesty, and Nutrition UI.

### Deliverables (Exact Files)
- `backend/app/data/foods_seed.json` — **50–60 verified South Indian & hostel foods** (macros + 12 nullable nutrient codes + Tamil aliases + serving portions + approx editable ₹ prices + source/version tags)
- `backend/app/db/seed.py` — extended with foods, aliases, nutrients, and Arun's synthetic 7-day log (5 complete, 2 incomplete days)
- `backend/app/sarvam/transliterate.py` — lazy cached Tamil→Latin fallback (`ta-IN`→`en-IN`)
- `backend/app/interpret/food_resolver.py` — exact 6-step pipeline from [SPECS.md](SPECS.md) (normalize → compound split → exact alias → RapidFuzz → cached transliterate → unresolved)
- `backend/app/nutrition/calculator.py` (NULL-safe lower bounds + mass coverage %)
- `backend/app/nutrition/assessment.py` (7-day pattern labels + `vit_b12_mcg`/`vit_d_mcg` non-assessable)
- `backend/app/nutrition/recommendations.py` (budget/diet/allergen/nutrient-priority meal ranker)
- Routes: `/api/foods/search`, `/api/meals`, `/api/day/complete`, `/api/nutrition/day`, `/api/nutrition/assessment`
- Frontend: `Nutrition` page (`NutritionCard`, coverage bar, 7-day completeness strip, manual food search/log, `"Synthetic 7-day history"` badge) + upgraded `ConfirmCard` ambiguity dropdown
- `backend/tests/test_nutrition.py` & `backend/tests/test_food_resolver.py`

### Day 2 Working Demo (~60 seconds)
1. Speak/type `"Morning moonu idli sambar, lunch rice dal curd"` → `ConfirmCard` splits `"rice dal curd"` into separate foods and resolves Tamil aliases (`இட்லி`, `சாம்பார்`).
2. Type `"Had some biryani"` → `ConfirmCard` leaves `qty=null` and prompts clarification (never invents grams).
3. Open **Nutrition** page → see lower-bound totals, mass coverage %, incomplete day banner, and **B12 / Vitamin D** displaying `"Not assessable from food logs"`.
4. Mark today complete → watch 7-day pattern update immediately.

### Strict Acceptance Criteria (Pass / Fail)
- [ ] `foods_seed.json` contains **≥50 verified foods**, every row having `source_name`, `source_version`, `approx_price_inr`, and ≥1 Tamil/Tanglish alias where applicable.
- [ ] `NULL` nutrients stay `None` in JSON and UI (`"Unknown — no source data"`), never coerced to `0`.
- [ ] Hand-calculated test cases in `test_nutrition.py` match calculated lower-bound totals and `coverage_pct` within `±0.01`.
- [ ] Incomplete days (`is_complete=0`) are never averaged as zero-intake days; `<4` complete days outputs `"insufficient_logging"`.
- [ ] `vit_b12_mcg` and `vit_d_mcg` always return `"not_assessable"`.
- [ ] `food_resolver` matches `"Itali"` → `idli` and `"Champaar"` → `sambar` via RapidFuzz, splits `"rice dal curd"`, and leaves unknown words unresolved (`food_id=None`, excluded from totals).
- [ ] Zero clinical diagnosis terms (`deficient`, `deficiency`, `anemic`) appear in UI copy or API strings.
- [ ] `pytest` exits `0`; local commit tagged `day2-demo`.

**Fallback if behind (>2h):** Hold at **50 foods** (do NOT chase 80–100 until Day 4 is green).

---

## Day 3 (Phase 3) — Exercise Intelligence & Cross-Domain Ripple Engine

**Goal:** Real deterministic workout + meal planning (`R1`–`R10` 4-stage pipeline), experimental `S(e)` heuristic, `PlanDiff` + `WhyTrace` JSON generation, and safety guarantees.

### Deliverables (Exact Files)
- `backend/app/data/exercises_seed.json` — **25–30 verified exercises** (all 6 movement patterns, `primary`/`secondary` muscles, `direct_ratio`, `equipment`, `risk_tags`, `home_suitable`, `substitution_group`, setup/work/rest timing, cues)
- `backend/app/exercise/readiness.py` (`green` / `amber` / `red` heuristic + soreness vs. pain separation)
- `backend/app/exercise/safety.py` (`R8` pain `risk_tags` exclusion + beginner set/RIR caps)
- `backend/app/exercise/planner.py` (compound-first, direct/indirect volume, `R1` time compression + basic antagonist supersets, experimental `S(e)`)
- `backend/app/planner/rules.py` (named assumption constants + `R1`–`R10` evaluators in exact 4-stage order)
- `backend/app/planner/ripple.py` (pure `plan_day(snapshot, previous_plan)` → `plan`, `diff`, `trace`)
- `backend/app/planner/templates.py` (deterministic EN/TA explanation templates + `tts_text_normalizer()`)
- Routes: `/api/readiness`, `/api/plan/today`, `/api/plan/replan`, `/api/plan/{id}/trace`, `/api/workouts/{plan_id}/sets`, `/api/feedback`
- Frontend: Bare-bones `PlanDiff` + `WhyPanel` wired to live `/api/plan/today` & `/api/interpret/{id}/confirm`
- `backend/tests/test_exercise_safety.py` & `backend/tests/test_ripple_determinism.py`

### Day 3 Working Demo (~90 seconds — Core Hero Logic!)
1. View Arun's baseline plan (60 min gym workout, ₹120 dinner, green readiness).
2. Submit `"Slept only 5 hours, legs romba sore. Today 30 minutes தான் இருக்கு, dinner-க்கு 70 rupees தான்."` → confirm.
3. Watch **real planner output** change **both** domains from the same `snapshot_hash`:
   - Workout drops to `≤30 min` with amber volume cut + superset (`R2` + `R1`).
   - Dinner switches to affordable recovery-protein combo `≤₹70` (`R2` + `R4`).
   - `WhyTrace` displays exact rules, triggers, provenance, and assumptions.
4. Submit `"My right shoulder hurts when I press overhead."` → `R8` excludes all `shoulder_overhead` exercises + displays safety notice.
5. Toggle **Gym closed** → `R3` swaps gym movements to home/dumbbell alternatives.

### Strict Acceptance Criteria (Pass / Fail)
- [ ] `exercises_seed.json` has **≥25 fully tagged exercises**, every gym-only movement having a valid `home_suitable` substitute.
- [ ] Determinism: identical `ContextSnapshot` + `rules_version` yields **byte-identical** `plan_json` and `snapshot_hash`.
- [ ] Cross-domain proof: the Recovery + Constraint update mutates **both** `workout` and `dinner` in the same replan transaction with `R1`, `R2`, `R4` recorded in `trace`.
- [ ] Safety: `R8` hard-excludes every risk-tagged exercise matching active pain region (tested across all pain mappings).
- [ ] Time guarantee: `estimated_time <= available_time_min` asserted before returning any workout plan.
- [ ] Budget guarantee: `sum(approx_price_inr) <= budget_inr` (or explicit honest shortfall flag when no valid combo fits).
- [ ] Rule conflict tests pass: `R10` gates `R2`/`R7` low-intake claims; `R8`/`R2`/`R3` execute before `R1`; `R5`/`R6` mutually exclusive.
- [ ] `pytest` exits `0`; local commit tagged `day3-demo`.

**Fallback if behind (>2h):** Use simple compound-first ranking instead of tuning `S(e)` weights; keep all `R1`–`R10` invariants intact.

---

## Day 4 (Phase 4) — Living Plan UI, Bulbul v3 TTS, Mobile Polish & Tanglish Eval

**Goal:** Transform working API slices into a calm, demo-worthy **Living Plan first** PWA with **Bulbul v3** Tamil audio readout, secondary views, HTTPS deploy, and real measured extraction eval.

### Deliverables (Exact Files)
- `backend/app/sarvam/tts.py` (`bulbul:v3`, `ratan`/`ishita`, SHA-256 `tts_cache`, `tts_text_normalizer()`)
- Route: `POST /api/tts`, `GET /api/progress/week`
- Frontend full polish matching [DESIGN.md](DESIGN.md):
  - `LivingPlan` home page (readiness badge, active constraints strip, workout + dinner cards, hero `PlanDiff` + `WhyPanel` with **Listen (தமிழ்)** button, persistent `MicBar` + 3 clickable chips)
  - `Train` page (exercise cues, swap button, simple set completion toggle, rest timer)
  - `Progress` page (weekly workout consistency, complete food days, accept/reject feedback log)
  - `Settings` page (Sarvam consent status/revoke, `"Reset synthetic demo"`, `DELETE /api/me`, API mode pill)
- `scripts/eval_tanglish.py` — runs **15–20 real Tamil/English/Tanglish utterances** against live `/api/interpret` and writes real metrics JSON
- Single-origin production build (`frontend/dist` served by FastAPI) deployed to HTTPS host

### Day 4 Working Demo (~3 minutes — Full Dress Rehearsal)
Run the exact 8-step **Recovery + Constraint Ripple** story from [PRD.md](PRD.md) Section 5 on **both desktop and a real phone** over the live HTTPS URL, including live mic → `ConfirmCard` → `PlanDiff` → **Listen (தமிழ்)** → **Nutrition** honesty view → **Gym closed** bonus click.

### Strict Acceptance Criteria (Pass / Fail)
- [ ] Stranger can open the HTTPS URL and complete the full 8-step demo with zero manual DB edits.
- [ ] `POST /api/tts` returns valid WAV audio; second click for identical explanation hits `tts_cache` (`cached: true`, `<100 ms`).
- [ ] Audio plays cleanly on desktop + mobile; TTS error never breaks or hides the text `WhyPanel`.
- [ ] Mobile layout verified clean at `360px` width (no horizontal overflow, `≥44px` tap targets, Tamil script renders crisply via `Noto Sans Tamil`).
- [ ] Real Chrome `MediaRecorder` upload tested over HTTPS (if codec rejected, `RIPPLE_ENABLE_FFMPEG=true` activated and re-tested).
- [ ] `scripts/eval_tanglish.py` produces real measured table (valid JSON %, Pydantic pass %, field accuracy, food resolution %, p50/p95 latency) — **zero fabricated numbers**.
- [ ] Local commit tagged `day4-demo`.

**Fallback if behind (>2h):** Skip P1 expansions (80–100 foods / 40–50 exercises) and keep Progress charts minimal. **Never cut** Living Plan, Diff+Why, Bulbul TTS, or real eval.

---

## Day 5 (Phase 5) — Feature Freeze, Verification, Video & Submission

**Goal:** Bulletproof reliability, honest documentation, compelling 3-minute demo video, and early submission before **Dec 30**.

### Schedule
- **Morning (Freeze at 12:00 PM):**
  - Run full `pytest` suite (all tests green).
  - Test `402` / offline fallback (temporarily blank `SARVAM_API_KEY` → verify manual mode banner + sample chips + text planning still work cleanly).
  - Verify `DELETE /api/me` + `"Reset synthetic demo"` + consent gate.
  - Scan repo for secrets (`git log -p | Select-String "SARVAM_API_KEY="`, confirm `.env` untracked).
  - Update [README.md](README.md) with real measured `eval_tanglish.py` results, architecture diagram, honest limitations, and live URL.
- **Afternoon:**
  - Pre-warm TTS cache on live HTTPS app.
  - Record crisp **3-minute demo video** (voice-over + real Tanglish clip + audible Bulbul playback + honest Nutrition screen).
  - Verify README setup steps work from scratch on a clean shell.
  - Confirm Hackathon leaderboard hygiene: 5/5 daily commits, 3/3 unique Sarvam products (`saaras:v4`, `sarvam-105b-conversations`, `bulbul:v3`), progress updates, 2 tagged social posts (`@SarvamAI`, `@SarvamForDevs`).
  - Submit before Dec 30 deadline with buffer.

### Final Ship Acceptance Criteria (Go / No-Go Gate)
- [ ] Live HTTPS URL responds `200` on `/` and `{"status":"ok","sarvam_mode":"live"}` on `/api/health`.
- [ ] Zero failing `pytest` tests; zero console errors during demo flow.
- [ ] Zero committed secrets in git history or public repo.
- [ ] Every metric in `README.md` matches actual script output (timestamped).
- [ ] Synthetic persona **Arun** clearly badged; medical/clinical disclaimers present; `S(e)` labeled experimental.
- [ ] 3-minute backup video recorded, played back, and uploaded/linked.
- [ ] Hackathon submission form confirmed received.

---

## P1 Stretch Backlog (ONLY if Day 4 finishes early)
1. Expand food DB from 50–60 → **80–100 verified foods**.
2. Expand exercise library from 25–30 → **40–50 exercises**.
3. Standing constraint promotion proposal (*"You used 30 min 4 times — make default?"*).
4. Richer weekly progress charts.

*Do not touch P1 items if any P0 acceptance criterion above is still red.*
