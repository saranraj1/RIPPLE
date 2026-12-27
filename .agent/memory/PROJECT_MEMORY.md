# RIPPLE — Project Memory

- **Project:** RIPPLE (*Your day changes. Your fitness plan adapts.*)
- **Track:** Sarvam AI Year-End Hackathon — Resolution Track 02 (*Hit the Gym*), Dec 25–30, 2026
- **Team:** Solo experienced developer, full-time
- **Core Stack:** Python `3.11.5`, `uv 0.9.26`, FastAPI, Pydantic `2.12.5`, `httpx 0.28.1`, SQLite + SQLAlchemy 2.x, RapidFuzz, React + TypeScript + Vite + Tailwind CSS
- **Archived Spec Docs (`docs/archive/`):** `PRD.md`, `TRD.md`, `SPECS.md`, `WORKFLOW.md` (active design system at root: `DESIGN.md`)
- **Archived Baseline Docs (`docs/archive/`):** `RIPPLE_PRODUCT_BASELINE.md`, `RIPPLE_ARCHITECTURE.md`, `RIPPLE_HACKATHON_EXECUTION_PLAN.md`, `RIPPLE_SCOPE_AND_RISKS.md`, `SARVAM_SPIKE_REPORT.md`
- **Key Live Findings (2026-12-24):**
  - `sarvam-105b-conversations` hit **10/10 Pydantic pass, p50 324.5 ms** with `json_object` + schema + 2 Tanglish few-shots (vs 7/10 with `json_schema strict=False`).
  - `saaras:v4` `mode="codemix"` did exact character-for-character Tanglish WAV round-trip (`2,651.6 ms`, `language_probability=1.0`). `keyterms` must be JSON array string.
  - `bulbul:v3` (`ratan`/`ishita`) returned `HTTP 200` (`1.3–2.4 s`). Both `language_code` and `target_language_code` accepted.
  - `/transliterate` returned phonetic strings (`Itali`, `Champaar`) — RapidFuzz stays primary.
- **Demo Persona:** Arun, 20, Chennai hostel, muscle gain, eggetarian, no nuts, synthetic 7-day history (5 complete, 2 incomplete).
- **Hero Feature:** Inspectable cross-domain `Plan Diff + Why Trace` (Recovery + Constraint Ripple).
