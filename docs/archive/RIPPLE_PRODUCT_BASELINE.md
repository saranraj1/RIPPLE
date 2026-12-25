# RIPPLE — Product Direction Baseline

- **Document:** `RIPPLE_PRODUCT_BASELINE.md` (Authoritative Product Direction)
- **Version:** `1.0.0`
- **Last Updated:** `2026-12-23`
- **Status:** `LOCKED BASELINE`
- **Hackathon:** Sarvam AI Year-End Hackathon (Online Sprint: Dec 25 – Dec 30, 2026) — Resolution Track 02: *Hit the Gym*
- **Source Docs Preserved:** [Plan.md](Plan.md) (original vision), [Feature addition.md](Feature%20addition.md) (exercise addendum), [SARVAM_SPIKE_REPORT.md](SARVAM_SPIKE_REPORT.md) (API due diligence)
- **Companion Docs:** [RIPPLE_ARCHITECTURE.md](RIPPLE_ARCHITECTURE.md) · [RIPPLE_HACKATHON_EXECUTION_PLAN.md](RIPPLE_HACKATHON_EXECUTION_PLAN.md) · [RIPPLE_SCOPE_AND_RISKS.md](RIPPLE_SCOPE_AND_RISKS.md)

> **Status Legend used across all canonical docs:**
> - **LOCKED** — Decided by the product owner; do not change silently.
> - **RECOMMENDED** — Engineering implementation choice supporting the locked baseline.
> - **EXPERIMENTAL** — Tunable heuristic / assumption requiring empirical testing.
> - **UNVERIFIED** — External API / data / runtime behavior not yet live-tested.
> - **DEFERRED** — Out of scope for the 5-day hackathon.
> - **OPEN** — Requires product-owner decision or live-test evidence.

---

## 1. Authoritative Locked Decisions

| Dimension | Locked Decision | Status |
| :--- | :--- | :--- |
| Product identity | **Adaptive Fitness Intelligence** | LOCKED |
| Exercise intelligence | **Balanced scope** (25–30 initial exercises; 40–50 expansion target) | LOCKED |
| Nutrition database | **80–100 food target** (staged: 50–60 initial verified foods) | LOCKED |
| Main demonstration | **Recovery + Constraint Ripple** (single cross-domain cascade) | LOCKED |
| Sarvam integrations | **Saaras v4**, **Sarvam 105B Conversations**, **Bulbul v3**, cached **Transliterate** fallback | LOCKED |
| UI direction | **Living Plan first** (home screen answers "What should I do today, given how my day is going?") | LOCKED |
| Development team | **One developer** (no parallel team assumed) | LOCKED |
| Developer availability | **Full-time** (5-day sprint) | LOCKED |
| Developer experience | **Experienced** | LOCKED |

---

## 2. Product Definition & Boundaries

- **Name:** RIPPLE
- **Tagline:** *Your day changes. Your fitness plan adapts.*
- **Core Thesis:** *One person. One evolving context. One coordinated fitness intelligence system.*
- **Core Engineering Principle:**
  > Sarvam understands and communicates. Deterministic engines calculate and decide. The context engine remembers. The Ripple planner coordinates. The user remains in control.

**RIPPLE IS:**
- An adaptive planning layer connecting nutrition, exercise, and recovery through one evolving `ContextSnapshot`.
- Safe by construction: all LLM proposals pass Pydantic validation, deterministic resolution, and explicit user confirmation before mutating state.

**RIPPLE IS NOT:**
- A calorie tracker, standalone workout logger, generic AI fitness chatbot, or siloed 5-tab dashboard.
- A medical diagnostic, nutrient-deficiency detector, supplement prescriber, or injury rehabilitation tool.

---

## 3. Core Differentiators (D1–D5)

| ID | Differentiator | Binding Rule | Status |
| :--- | :--- | :--- | :--- |
| **D1** | Cross-domain adaptive intelligence | A single context change must be able to influence both nutrition and exercise from the same updated `ContextSnapshot` (e.g., poor recovery → conservative workout + recovery-food priorities). | LOCKED |
| **D2** | Epistemically honest nutrition intelligence | Distinguish no food logged, incomplete day, incomplete nutrient data, low recorded intake on complete days, and non-assessable nutrients (B12, Vitamin D). `NULL` ≠ `0`. Lower-bound totals + coverage %. Never diagnose clinical deficiency. | LOCKED |
| **D3** | Inspectable Plan Diff + Why (Hero Feature) | Every plan change renders previous vs. new plan, changed vs. unchanged items, fired rule IDs (`R1`–`R10`), influencing inputs, and preserved constraints — generated strictly from real planner output + trace. | LOCKED |
| **D4** | Tamil-English voice interaction | Natural Tanglish push-to-talk with editable transcript, confirmation card, and manual/text fallback. Zero unconfirmed state mutations. | LOCKED |
| **D5** | Evidence-conscious exercise intelligence | Compound-first selection, direct vs. indirect volume accounting, fatigue/time/safety awareness. Heuristic score `S(e)` is labeled experimental, never validated physiology. | LOCKED |

---

## 4. Target User & Main Demo Narrative

**Synthetic Persona (clearly badged in UI as `"Synthetic 7-day history"`):**
- **Arun, 20** · Chennai hostel · Muscle-gain goal · Vegetarian with eggs · Limited daily food budget · Gym + home dumbbell/bodyweight fallback.

**Primary Demo: Recovery + Constraint Ripple (~3 minutes)**
1. Show Arun's starting **Living Plan** (baseline 60 min gym workout, ₹120 dinner budget, green readiness, 5/7 synthetic complete food-log days).
2. Capture a Tamil-English voice update (with clickable text fallback chip if mic/API fails):
   - Poor sleep/recovery (e.g., 5 hrs sleep, sore legs) + limited available time (30 min) + reduced dinner budget (₹70).
3. Display live Saaras v4 transcript (editable) and Sarvam 105B structured extraction proposal.
4. Show deterministic food/constraint resolution + user **Confirmation Card**.
5. User confirms → events appended → `ContextSnapshot` rebuilt (new `snapshot_hash`).
6. Deterministic **Ripple Planner** runs and updates **both** workout and dinner from the same snapshot (`R1` + `R2` + `R4`).
7. Render real **Plan Diff + Why Panel** (what changed, what stayed unchanged, which rules fired, exact inputs).
8. Play short **Bulbul v3** Tamil spoken explanation (on-click, cached).
9. Show **Nutrition Honesty** panel: lower-bound totals, coverage %, incomplete day notice, and B12 / Vitamin D marked `"Not assessable from food logs"`.

**Demo integrity rule:** Never hardcode the final plan or manually author the Plan Diff. All values come from the actual planner and seeded dataset.

---

## 5. UI Direction — Living Plan First

- **Home Screen (`/`):** Answers *"What should I do today, given how my day is going?"* Shows:
  1. Readiness badge (`Green` / `Amber` / `Red` + pain warning if active)
  2. Active constraints strip (time, budget, gym/home)
  3. Today's workout card (adapted exercises, duration, supersets if triggered)
  4. Today's meal priority card (affordable, nutrition-aware suggestions with `"Approx. price — editable"`)
  5. **Plan Diff + Why Panel** (hero artifact, expandable rule trace + Tamil audio play button)
  6. Persistent push-to-talk **Voice/Text Input Bar** + **Confirmation Card** drawer
- **Secondary Routes (clean top/bottom nav, never hiding the Living Plan):**
  - `Nutrition` (daily macros/micros, coverage %, 7-day completeness, food logging)
  - `Train` (active session view, simple set logging, timer, exercise swaps)
  - `Progress` (consistency, history, recommendation feedback)
  - `Settings & Privacy` (Sarvam consent toggle, synthetic data banner/reset, delete-all-data)

---

## 6. Reconciled Conflicts vs. Legacy Docs

| Legacy Conflict | Resolution in Locked Baseline |
| :--- | :--- |
| [Plan.md](Plan.md) L666 (50–60 exercises) vs [Feature addition.md](Feature%20addition.md) L133 (60–80 exercises) | Superseded by **LOCKED balanced scope**: 25–30 initial verified exercises, 40–50 expansion target. |
| [Feature addition.md](Feature%20addition.md) adds 3 extra tables, 9 advanced methods (BFR, myo-reps, cluster sets), ROM/resistance biomechanics | **DEFERRED** out of critical path. Retain only compound-first, direct/indirect sets, basic supersets, substitutions, and experimental `S(e)` heuristic. |
| [Plan.md](Plan.md) L1393 puts Tamil TTS in `P1` | Promoted to **LOCKED primary integration** (`Bulbul v3`) — completes voice-in/voice-out loop and satisfies 3/3 unique Sarvam products leaderboard cap. *(See independent caveat in [RIPPLE_SCOPE_AND_RISKS.md](RIPPLE_SCOPE_AND_RISKS.md).)* |
| [Plan.md](Plan.md) L1313 demo Scene 4 showed parallel single-domain changes | Upgraded to **Recovery + Constraint Ripple** so one update causally adapts both workout and dinner. |
| [Plan.md](Plan.md) L1161 assumes 5 parallel tracks (A–E) | Superseded by **LOCKED solo developer** vertical-slice plan in [RIPPLE_HACKATHON_EXECUTION_PLAN.md](RIPPLE_HACKATHON_EXECUTION_PLAN.md). |
