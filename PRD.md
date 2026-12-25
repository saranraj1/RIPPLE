# RIPPLE — Product Requirements Document (PRD)

- **Version:** `1.0.0`
- **Last Updated:** `2026-12-25`
- **Status:** `READY FOR PROTOTYPE`
- **Hackathon:** Sarvam AI Year-End Hackathon (Dec 25 – Dec 30, 2026) — Track 02: *Hit the Gym*
- **Team:** Solo experienced developer, full-time
- **Related Docs:** [TRD.md](TRD.md) · [SPECS.md](SPECS.md) · [DESIGN.md](DESIGN.md) · [WORKFLOW.md](WORKFLOW.md) · [RIPPLE_PRODUCT_BASELINE.md](RIPPLE_PRODUCT_BASELINE.md)

---

## 1. Problem Statement & Product Promise

Indian college students juggling hostel food, fluctuating budgets, exam schedules, occasional gym closures, and poor sleep face a **coordination tax**:
- Calorie trackers count macros without knowing you slept 5 hours or only have ₹70 for dinner.
- Workout apps prescribe 60-minute gym sessions when the gym is closed and you only have 30 minutes.
- Chatbots give generic advice without updating a structured plan or keeping nutrition math honest.

**Product Promise:** *Your day changes. Your fitness plan adapts.*  
**Engineering Principle:** *Sarvam understands and communicates. Deterministic engines calculate and decide. The context engine remembers. The Ripple planner coordinates. The user remains in control.*

---

## 2. Primary Persona (Synthetic Demo User)

| Field | Value |
| :--- | :--- |
| Name | **Arun** (badged in UI as `"Synthetic 7-day history"`) |
| Age / Location | 20 · Chennai hostel |
| Goal | Muscle gain (`muscle_gain`) |
| Diet / Allergens | Vegetarian with eggs (`eggetarian`) · No nuts |
| Experience | Beginner–intermediate (`beginner`) |
| Default Constraints | `time_min = 60`, `gym_ok = true`, `equipment = ["gym_full", "dumbbells", "bodyweight"]`, `dinner_budget_inr = 120` |
| Seeded History | 7 prior days (5 complete days, 2 incomplete days) so `R7`/`R10` honesty states demonstrate immediately |

---

## 3. Core User Stories & Functional Requirements

### FR-1 — Consent, Demo Session & Data Control (P0)
- **US-1.1:** As a user, I can start Arun's demo session in 1 click without creating an account.
- **US-1.2:** Before my first voice/text call hits Sarvam AI, I see a clear consent dialog stating audio/text is sent server-side to Sarvam AI (India residency) for transcription, extraction, and optional TTS. I must explicitly check consent (`POST /api/consent`).
- **US-1.3:** I can delete all my stored data from Settings (`DELETE /api/me`), cascading across every user table.

### FR-2 — Push-to-Talk Tanglish Voice & Text Input (P0)
- **US-2.1:** From the persistent `MicBar` on the Living Plan, I can record up to **29 seconds** of Tamil, English, or code-mixed Tanglish audio and upload it (`POST /api/voice/transcribe`).
- **US-2.2:** I immediately see the **editable transcript** before extraction runs.
- **US-2.3:** If microphone permission fails, browser codec is unsupported, or Sarvam returns an error (`400`/`402`/`413`/`429`), I can type or tap **clickable sample Tanglish chips** seamlessly.

### FR-3 — Validated Extraction & Confirmation Card (P0)
- **US-3.1:** Submitting the transcript calls `POST /api/interpret` (`sarvam-105b-conversations`), returning a strictly validated proposal + deterministically resolved food/constraint matches.
- **US-3.2:** I see a **Confirmation Card** listing every extracted meal item, quantity, unit, constraint, sleep/soreness/pain signal, and any `needs_clarification` chips (e.g., ambiguous food match or vague quantity like `"some biryani"`).
- **US-3.3:** Nothing modifies my stored state or plan until I click **Confirm** (`POST /api/interpret/{id}/confirm`). I can edit or remove any item inline before confirming.

### FR-4 — Context Engine & Cross-Domain Ripple Planning (P0)
- **US-4.1:** Confirming appends immutable events (`meal_logged`, `workout_logged`, `readiness_reported`, `constraint_set`, `feedback_given`, `safety_flag_raised`) and deterministically rebuilds `ContextSnapshot` with a SHA-256 `snapshot_hash`.
- **US-4.2:** A single Recovery + Constraint update (e.g., 5 hrs sleep + 30 min time + ₹70 dinner budget) causally updates **both** today's workout (`R2` + `R1`) and today's meal priorities (`R2` + `R4`).
- **US-4.3:** Pain flags (`R8`) are strictly separated from soreness and exclude aggravating `risk_tags` exercises with a non-diagnostic safety notice.
- **US-4.4:** Gym unavailability (`R3`) swaps gym-only movements for `home_suitable` alternatives matching available equipment.
- **US-4.5:** Missed workouts (`R9`) reorganize without adding compensatory volume.

### FR-5 — Hero Feature: Inspectable Plan Diff + Why Panel (P0)
- **US-5.1:** After every replan, the Living Plan renders a side-by-side / stacked **Plan Diff** showing:
  - Previous vs. New workout (exercises added/removed/swapped, sets, estimated duration)
  - Previous vs. New dinner/meal priorities (foods, approx price, key nutrient focus)
  - Explicitly unchanged items (`"Preserved"`)
- **US-5.2:** Every change links to a **Why Panel** entry showing: fired rule ID (`R1`–`R10`), human-readable trigger, exact input values, provenance (`user_stated` / `default` / `system_inferred`), and assumptions.
- **US-5.3:** Diff and trace are generated strictly from real planner JSON — never hardcoded demo strings.

### FR-6 — Tamil Spoken Explanation via Bulbul v3 TTS (P0)
- **US-6.1:** Clicking **Listen (தமிழ்)** inside the Why Panel calls `POST /api/tts` (cached by SHA-256) and plays a short spoken summary of the plan change in Tamil/Tanglish.
- **US-6.2:** Audio synthesis is strictly on-click (never auto-played on render). If TTS fails, the text explanation stays intact and playable button shows a clean retry/unavailable state.

### FR-7 — Epistemically Honest Nutrition Intelligence (P0)
- **US-7.1:** Seed **50–60 verified South Indian & hostel foods** (P1 expansion target: 80–100) with Tamil aliases, portion sizes, approx editable prices, and 12 nullable nutrient columns.
- **US-7.2:** Unknown nutrient values remain `NULL` (never treated as `0`). Totals display as lower bounds with mass-based coverage % (e.g., `"≥ 410 mg calcium (84% food mass covered)"`).
- **US-7.3:** Days are marked complete explicitly (`POST /api/day/complete`). Incomplete days never count as zero-intake days.
- **US-7.4:** **B12** and **Vitamin D** explicitly display `"Not assessable from food logs"`.
- **US-7.5:** Wording always describes food logs (never clinical deficiency diagnoses).

### FR-8 — Secondary Views: Nutrition, Train, Progress, Settings (P0 core / P1 polish)
- **Nutrition:** Daily macro/micro cards, coverage bars, 7-day completeness calendar strip, manual food search & log.
- **Train:** Today's adapted workout list, execution cues, swap exercise button, simple set completion toggle, rest timer.
- **Progress:** Weekly workout consistency, logged meal completeness count, accept/reject feedback log.
- **Settings & Privacy:** Sarvam consent status/revoke, `"Reset synthetic demo"`, `DELETE /api/me`, API mode indicator (`Live` vs `Manual fallback`).

---

## 4. Non-Functional Requirements

| Category | Requirement |
| :--- | :--- |
| Security | `SARVAM_API_KEY` lives exclusively in backend `.env` / host env vars. Never shipped to browser or committed to git. |
| Privacy | Explicit consent recorded prior to external Sarvam calls. Raw health transcripts excluded from server access logs. |
| Determinism | Identical `ContextSnapshot` + `rules_version` must produce byte-identical `plan_json` and `snapshot_hash`. |
| Latency Budgets | STT read timeout `15s`, LLM read timeout `12s` (observed p50 `324.5 ms`), TTS read timeout `10s` (observed `1.3–2.4 s`), Transliterate `5s` (observed `589–831 ms`). Never chain STT+LLM+TTS in one blocking request. |
| Reliability | `402` circuit-breaks Sarvam into manual mode; `429`/`503` max 1 jittered retry; malformed LLM output never mutates DB state. |
| Responsiveness | Usable on 360px mobile viewport (Android Chrome / iOS Safari) and 1280px desktop. |
| Safety | Zero medical diagnoses, supplement prescriptions, rehab exercises, or aggressive calorie-deficit targets. |

---

## 5. Primary Demo Acceptance Story (3 Minutes)

1. Open `/` → Arun's baseline Living Plan (60 min gym workout, ₹120 dinner, green readiness, `"Synthetic 7-day history"` badge).
2. Tap mic (or sample chip) → `"Slept only 5 hours, legs romba sore. Today 30 minutes தான் இருக்கு, dinner-க்கு 70 rupees தான்."`
3. Editable transcript appears → click **Parse**.
4. Confirmation Card shows `sleep_hours: 5`, `soreness: legs (3)`, `time_min: 30`, `budget_inr: 70 (dinner)`. Click **Confirm & Replan**.
5. Living Plan animates into **Plan Diff + Why**:
   - **Workout:** Amber readiness (`R2`) cuts volume & avoids heavy lower-body load + `R1` compresses to ≤30 min with basic superset.
   - **Dinner:** `R2` + `R4` prioritize affordable high-protein recovery foods ≤₹70 (approx).
   - **Unchanged:** Standing diet (`eggetarian`), allergens (`no nuts`), pain rules intact.
6. Click **Listen (தமிழ்)** → Bulbul v3 plays spoken explanation.
7. Open **Nutrition** tab → show lower-bound totals, coverage %, incomplete day banner, and B12/Vit D `"Not assessable from food logs"`.
8. Bonus click (10 s): toggle **Gym closed** → `R3` swaps gym movements to home/dumbbell equivalents live.

---

## 6. Out of Scope (Explicit Non-Goals)

- Native iOS/Android app, streaming WebSocket STT, camera food-label OCR (`Sarvam Vision`/`Extract`), `Sarvam Prism`, vector DBs / `EmbeddingGemma 2`, wearables, pose estimation, BFR/myo-reps/cluster sets, full recipe builder, social feed, multi-user OAuth auth.
