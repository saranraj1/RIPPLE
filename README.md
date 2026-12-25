# RIPPLE

**Your day changes. Your fitness plan adapts.**

RIPPLE is an adaptive, context-aware personal fitness intelligence system built for the **Sarvam AI Year-End Hackathon (Track 02: Hit the Gym)**. It coordinates nutrition, exercise, and recovery through one evolving `ContextSnapshot` and speaks natural Tamil-English (Tanglish).

> **Engineering Principle:** Sarvam understands and communicates. Deterministic engines calculate and decide. The context engine remembers. The Ripple planner coordinates. The user remains in control.

---

## Key Capabilities

- **Cross-Domain Ripple Planning (`R1`–`R10`):** A single update (e.g., 5 hrs sleep, legs sore, 30 min available, ₹70 dinner budget) causally adapts **both** today's workout and dinner priorities from the same `snapshot_hash`.
- **Hero Plan Diff + Why Trace:** Inspect what changed, what stayed unchanged, which rule fired, and the exact inputs/provenance — generated deterministically, never hardcoded.
- **Epistemically Honest Nutrition:** `NULL` stays `NULL` (never zero), lower-bound totals with mass-based data coverage %, explicit incomplete-day states, and B12/Vitamin D marked `"Not assessable from food logs"`.
- **Tamil-English Voice Loop (Server-Side Sarvam AI):**
  - **Saaras v4** (`POST /speech-to-text`, `mode="codemix"`) — Tanglish push-to-talk STT
  - **Sarvam 105B Conversations** (`POST /v2/chat/completions`, `json_object` + 2-shot) — structured proposal extraction (never mutates state without user confirmation)
  - **Bulbul v3** (`POST /text-to-speech`) — cached on-click Tamil spoken explanation of the Plan Diff
  - **Transliterate** (`POST /transliterate`) — lazy cached fallback for food alias matching

---

## Architecture

```text
Browser mic/text (Living Plan PWA — React/TS/Vite/Tailwind)
  → POST /api/voice/transcribe       [FastAPI → Saaras v4 STT]
  → Editable transcript
  → POST /api/interpret              [FastAPI → Sarvam 105B Conversations → Pydantic v2 → Food Resolver]
  → User Confirmation Card (never auto-committed)
  → POST /api/interpret/{id}/confirm
  → Append-only Events → ContextSnapshot (SHA-256 hash)
  → Deterministic Ripple Planner (R1–R10) → Plan Diff + Why Trace
  → POST /api/tts (on-click, cached) [FastAPI → Bulbul v3 TTS]
```

---

## Verified Status & Evaluation Results (2026-12-25)

- **All 5 phases + final polish complete** on `feat/day1-vertical-slice` (`day1-demo` → `day5-ship-ready` + polish fixes).
- **Automated suite (`pytest`):** **25 passed, 0 failed** (`17.00s`) — consent grant/revoke/gate, idempotent confirm, cascade delete, NULL≠0, coverage %, incomplete-day gating, realistic dinner composition, compound split, Tamil aliases (`milk`, `அடை`, `சுண்டல்`, `whey`, `கடலை மிட்டாய்`), `R8` pain exclusion (`shoulder`/`knee`/`back`/`wrist`/`elbow`/`neck`/`ankle`) + non-dead-end alternatives (`landmine_press`, hip thrust/bridge), zero-equipment bodyweight workout, `R3` gym-closed swap + substitutes, `R1` honest time calc, 72h `recent_muscles` cutoff, constraint scope precedence, determinism, cross-domain ripple, TTS SHA-256 cache, progress rollup.
- **Offline / `degraded_manual` check:** Verified (`SARVAM_API_KEY=""` → `sarvam_mode: "degraded_manual"`, planner rules `R3, R1, R7, R4, R5`, Nutrition, and Progress all continue working).
- **Live 15-Utterance Tanglish Eval (`scripts/eval_tanglish.py`, 2026-12-25):**
  - Strict Pydantic v2 pass rate: **15/15 (100.0%)**
  - Field-level extraction accuracy (time/budget/gym/sleep/pain/clarification): **10/10 (100.0%)**
  - Deterministic food resolution rate: **14/14 (100.0%)**
  - Latency: **p50 490.5 ms** · **p95 934.9 ms**
- **Frontend build:** `tsc -b && vite build` clean (`dist/`, served single-origin by FastAPI at `/`).
- **Secret hygiene:** `TRACKED_ENV=[]`, `SECRET_LOG_HITS=0`.

---

## Quickstart (Run Locally)

```powershell
# 1. Configure API key (never commit .env)
Copy-Item .env.example .env
# Paste your SARVAM_API_KEY into .env

# 2. Backend (seeds 80 foods, 46 exercises, and Arun's synthetic 7-day history)
cd C:\project\RIPPLE\backend
.\.venv\Scripts\python.exe -m app.db.seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# 3. Open http://localhost:8000 (serves built frontend single-origin)
#    Or run frontend dev server: cd frontend && npm run dev (http://localhost:5173)
```

### Deploy via Docker (Single Origin)
```powershell
docker build -t ripple-app .
docker run -p 8000:8000 -e SARVAM_API_KEY="YOUR_KEY" ripple-app
```

---

## 3-Minute Demo Script (Synthetic Persona: Arun)

1. Open `/` → show Arun's **Living Plan** (baseline workout, dinner, readiness, `Synthetic demo` badge).
2. Click consent modal → accept Sarvam AI processing.
3. Speak or click `"Slept only 5 hours, legs romba sore. Today 30 minutes தான் இருக்கு, dinner-க்கு 70 rupees தான்."` → **Parse**.
4. Review **Confirm Input** card (extracted time/budget/sleep/soreness, `No pain flag detected.`) → **Confirm & Replan**.
5. Show **Plan Diff & Why** adapting **both** Workout (`R2` + `R1`) and Dinner (`R2` + `R4`) live from the same `snapshot_hash`.
6. Click **`▶ Listen · தமிழ்`** → Bulbul v3 spoken explanation (SQLite SHA-256 cached on replay).
7. *(15s safety beat)* Speak/enter `"My right shoulder hurts when I press overhead."` → **Confirm & Replan** → show red **`R8`** exclusion badge dropping overhead pressing movements automatically.
8. Tap **Gym open** → `R3` swaps gym movements to home-suitable alternatives live (and show per-exercise **Swap** in **Train**).
9. Open **Nutrition** → show lower-bound totals, mass coverage %, 7-day completeness, `Synthetic 7-day history` label, and **B12 / Vitamin D** marked `"Not assessable from food logs"`.

---

## Pending Manual Checks (Before Final Submission)
- [ ] Run live `docker build` + deploy to HTTPS host (Render / Railway / Fly.io).
- [ ] Test real Chrome `.webm` and iOS Safari `.mp4` `MediaRecorder` uploads over HTTPS.
- [ ] Human ear-check of generated Tamil TTS playback (`₹62` / `28 minutes`).
- [ ] Record 3-minute backup demo video and submit before **Dec 30**.

---

## Privacy, Safety & Limitations

- Voice/text is sent server-side to Sarvam AI (India data residency) only after explicit user consent.
- Demo user **Arun** uses clearly badged synthetic 7-day history.
- Nutrient data (`80` foods) carries `source_name: "IFCT_2017_USDA_cooked_est"` (cooked-dish estimates informed by IFCT 2017 / USDA). Reference values follow ICMR-NIN 2020 sedentary male RDAs (`protein_g: 60 g` prototype goal vs `54 g` sedentary RDA).
- Exercise heuristic `S(e)` is an experimental engineering heuristic, not validated physiology.
- Food prices are approximate and user-editable. RIPPLE never diagnoses deficiencies, prescribes supplements, or gives injury-rehab instructions.

---

## Documentation Index

[PRD.md](PRD.md) · [TRD.md](TRD.md) · [SPECS.md](SPECS.md) · [DESIGN.md](DESIGN.md) · [WORKFLOW.md](WORKFLOW.md) · [RIPPLE_5DAY_MASTER_PLAN.md](RIPPLE_5DAY_MASTER_PLAN.md) · [RIPPLE_PRODUCT_BASELINE.md](RIPPLE_PRODUCT_BASELINE.md) · [RIPPLE_ARCHITECTURE.md](RIPPLE_ARCHITECTURE.md) · [RIPPLE_SCOPE_AND_RISKS.md](RIPPLE_SCOPE_AND_RISKS.md) · [SARVAM_SPIKE_REPORT.md](SARVAM_SPIKE_REPORT.md)
