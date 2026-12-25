# RIPPLE — Current Status

- **Last Updated:** `2026-12-25`
- **Phase:** **Day 1 Complete (`day1-demo`)** → Ready for Day 2 (Honest Nutrition Engine)

## Completed
- [x] Official Sarvam AI docs spike & live API verification (`SARVAM_SPIKE_REPORT.md`)
- [x] Full spec suite (`PRD.md`, `TRD.md`, `SPECS.md`, `DESIGN.md`, `WORKFLOW.md`, `RIPPLE_5DAY_MASTER_PLAN.md`) + `.agent/`
- [x] **Day 1 vertical slice on `feat/day1-vertical-slice` (tag `day1-demo`):**
  - Backend: FastAPI + SQLAlchemy 2.0 (12-table SQLite WAL schema, `PRAGMA foreign_keys=ON`), Arun seed, live-verified `sarvam/` gateway (`client.py`, `stt.py`, `llm.py`), Pydantic v2 extraction + 1 repair retry, append-only `events`, deterministic `ContextSnapshot` v0 hash
  - Frontend: React + TS + Vite + Tailwind + `Noto Sans Tamil` (`ConsentModal`, `MicBar`, `ConfirmCard`, `App.tsx`) — built cleanly (`frontend/dist`) and served single-origin by FastAPI
  - Lightweight multi-stage `Dockerfile` ready for Render/Railway
  - Verified: `5/5 pytest` passed, `npm run build` passed, live E2E Tanglish API smoke passed (`attempts=1`, `snapshot_hash` updated, `DELETE /api/me` cascaded)

## Pending (Next)
- [ ] Day 2: Seed 50–60 Indian/hostel foods, `food_resolver.py` + cached `transliterate.py`, NULL-safe `calculator.py`, `assessment.py`, Nutrition UI
- [ ] Real Chrome `.webm` & iOS Safari `.mp4` mic upload check & ear-check of TTS `.wav` files
