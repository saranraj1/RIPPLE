# RIPPLE — Current Status

- **Last Updated:** `2026-12-25`
- **Phase:** **Day 2 Complete (`day2-demo`)** → Ready for Day 3 (Exercise DB + Ripple Engine)

## Completed
- [x] Official Sarvam AI spike & live API verification (`SARVAM_SPIKE_REPORT.md`)
- [x] Specs locked (`PRD.md`, `TRD.md`, `SPECS.md`, `DESIGN.md` v2.0 Obsidian + Volt, `WORKFLOW.md`, `RIPPLE_5DAY_MASTER_PLAN.md`)
- [x] Day 1 vertical slice (`day1-demo`) + Obsidian + Volt UI (`e33725e`)
- [x] **Day 2 Honest Nutrition Engine (`day2-demo`):**
  - 55 South Indian & hostel foods (`foods_seed.json`) with Tamil/Tanglish aliases, nullable 12-nutrient schema, approx editable ₹ prices
  - Arun synthetic 7-day log (5 complete, 2 incomplete days)
  - `sarvam/transliterate.py` (lazy cached fallback) + `interpret/food_resolver.py` (normalize → exact → compound split → RapidFuzz → transliterate → unresolved)
  - `nutrition/calculator.py` (NULL-safe lower bounds + mass coverage %), `assessment.py` (7-day honesty + B12/Vit D non-assessable), `recommendations.py` (budget/diet/allergen ranker)
  - Live routes (`/api/foods/search`, `/api/meals`, `/api/day/complete`, `/api/nutrition/day`, `/api/nutrition/assessment`) + live **Nutrition** tab
  - Verified: `10/10 pytest` passed, `tsc --noEmit && npm run build` clean

## Pending (Next)
- [ ] Day 3: Seed 25–30 exercises, `readiness.py`, `safety.py`, `exercise/planner.py`, `planner/rules.py` (`R1`–`R10`), `ripple.py`, live **Plan Diff + Why** wiring
- [ ] Day 4: `Bulbul v3` TTS + cache, `eval_tanglish.py`, PWA manifest, mobile mic test
