# RIPPLE — Current Status

- **Last Updated:** `2026-12-25`
- **Phase:** **Day 4 Complete (`day4-demo`)** → Ready for Day 5 (Freeze, Offline/402 Check, Demo Video & Ship)

## Completed
- [x] Official Sarvam AI spike & live API verification (`SARVAM_SPIKE_REPORT.md`)
- [x] Full spec suite + Obsidian + Volt UI (`DESIGN.md` v2.0)
- [x] Day 1 (`day1-demo`) — FastAPI, 12-table SQLite, live Sarvam STT/LLM gateway, consent gate, Dockerfile
- [x] Day 2 (`day2-demo`) — 55 South Indian/hostel foods (`IFCT_2017_USDA_cooked_est`), `food_resolver.py`, NULL-safe `calculator.py`, `assessment.py`, live **Nutrition** tab
- [x] Day 3 (`day3-demo`) — 28 curated exercises, `readiness.py`, `safety.py`, `planner.py`, 4-stage `R1`–`R10` Ripple engine, live **Living Plan** Diff & Why
- [x] **Day 4 (`day4-demo`) — Bulbul v3 TTS Cache, Train/Progress UI, PWA Manifest & Real Tanglish Eval:**
  - `sarvam/tts.py` (`bulbul:v3`, SHA-256 SQLite `tts_cache`, `tts_text_normalizer`) + `POST /api/tts` + live **Listen · தமிழ்** playback
  - `GET /api/progress/week` + `TrainView.tsx` (set logging, rest timer, feedback) + `ProgressView.tsx`
  - PWA `manifest.json` + `ripple-icon.svg` + `theme-color` (installable on Android Chrome)
  - Verified: `18/18 pytest` passed, `tsc --noEmit && npm run build` clean
  - **Live 15-utterance Tanglish eval (`scripts/eval_tanglish.py`):** Pydantic pass **15/15 (100%)**, field accuracy **10/10 (100%)**, food resolution **13/14 (92.9%)**, p50 **594.1 ms**, p95 **1073.5 ms**

## Pending (Day 5)
- [ ] Real Chrome `.webm` / iOS `.mp4` mic upload check & ear-check TTS `.wav` playback
- [ ] Test `402`/manual fallback with blank `SARVAM_API_KEY`, secret scan, 3-min demo video, HTTPS deploy & submit
