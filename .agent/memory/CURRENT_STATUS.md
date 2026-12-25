# RIPPLE — Current Status

- **Last Updated:** `2026-12-25`
- **Phase:** **Day 3 Complete (`day3-demo`)** → Ready for Day 4 (Bulbul v3 TTS, Train/Progress UI, Tanglish Eval, PWA Manifest)

## Completed
- [x] Official Sarvam AI spike & live API verification (`SARVAM_SPIKE_REPORT.md`)
- [x] Full spec suite + Obsidian + Volt UI (`DESIGN.md` v2.0)
- [x] Day 1 (`day1-demo`) — FastAPI, 12-table SQLite, live Sarvam STT/LLM gateway, consent gate, Dockerfile
- [x] Day 2 (`day2-demo`) — 55 South Indian/hostel foods, `food_resolver.py` (+ cached `/transliterate`), NULL-safe `calculator.py`, `assessment.py`, live **Nutrition** tab
- [x] **Day 3 (`day3-demo`) — Exercise Intelligence & Cross-Domain Ripple Engine:**
  - 28 curated exercises (`exercises_seed.json`) with `home_suitable` swaps across every movement pattern
  - `exercise/readiness.py` (green/amber/red heuristic), `safety.py` (`R8` pain risk-tag exclusion + beginner caps), `planner.py` (compound-first, direct/indirect volume, `R1` time compression + supersets, experimental `S(e)`)
  - `planner/rules.py` (Trace + `compute_plan_diff`), `templates.py` (`tts_text_normalizer` + Tamil summary), `ripple.py` (4-stage deterministic `R1`–`R10`)
  - Live routes (`/api/readiness`, `/api/plan/today`, `/api/plan/replan`, `/api/plan/{id}/trace`, `/api/workouts/{plan_id}/sets`, `/api/feedback`) + live **Living Plan** (Workout, Dinner, **Plan Diff & Why**, Gym Open/Closed `R3` toggle)
  - Verified: `16/16 pytest` passed, `tsc --noEmit && npm run build` clean

## Pending (Next)
- [ ] Day 4: `sarvam/tts.py` (`bulbul:v3` + SHA-256 `tts_cache`), wire **Listen · தமிழ்**, build **Train** + **Progress** views, `scripts/eval_tanglish.py` (15–20 real utterances), PWA `manifest.json`, real mobile mic test
- [ ] Day 5: Feature freeze, `402`/offline fallback check, README real eval metrics, 3-min demo video
