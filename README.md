# RIPPLE

**Your day changes. Your fitness plan adapts.**

RIPPLE is an adaptive, context-aware personal fitness intelligence system built for the **Sarvam AI Year-End Hackathon (Track 02: Hit the Gym)**. It coordinates nutrition, exercise, and recovery through one evolving `ContextSnapshot` and speaks natural Tamil-English (Tanglish).

> **Engineering Principle:** Sarvam understands and communicates. Deterministic engines calculate and decide. The context engine remembers. The Ripple planner coordinates. The user remains in control.

---

## Key Capabilities

- **Cross-Domain Ripple Planning (`R1`–`R11`):** A single update (e.g., 5 hrs sleep, legs sore, 30 min available, ₹70 dinner budget) causally adapts **both** today's workout and dinner priorities from the same deterministic `snapshot_hash`.
- **Hero Plan Diff + Why Trace:** Inspect what changed, what stayed unchanged, which rule fired, and the exact inputs/provenance — generated deterministically, never hardcoded.
- **Hybrid Exercise Visual Guidance (46 Exercises, 100% Offline):**
  - **8 bespoke Forest-Obsidian editorial hero illustrations** (`bb_bench`, `landmine_press`, `goblet_squat`, `db_row`, `push_up`, `glute_bridge`, `plank`, `bird_dog`) rendered natively in `#EAD8B7` champagne-sand and `#8AB870` sage green.
  - **42 bundled public-domain 2-frame pose pairs** (`free-exercise-db`, Unlicense) with dark-mode editorial tinting and **Start ↔ Peak** crossfade playback (`prefers-reduced-motion` aware).
  - **Interactive How-To Drawer** on both active **Train** cards and all **46 Customize Library** cards: **Editorial Diagram / 2-Step Photo** toggle, numbered form checklist, **`R8` shoulder-safe / `R11` override** notes, and **1-tap Tamil audio form cues via Bulbul v3**.
  - Dedicated exercise-ID-aware SVGs for `mobility_flow`, `band_pull_apart`, `thoracic_mobility`, and `landmine_press` (angled 45° arc, never a misleading overhead press).
- **Epistemically Honest Nutrition:** `NULL` stays `NULL` (never zero), lower-bound totals with mass-based data coverage %, explicit incomplete-day states, unit-scaled `% RDA / ₹` dinner recommendations, per-user editable hostel/mess food prices (`UserFoodPriceOverride`), and B12/Vitamin D marked `"Not assessable from food logs"`.
- **Tamil-English Voice Loop (Server-Side Sarvam AI):**
  - **Saaras v4** (`POST /speech-to-text`, `mode="codemix"`) — Tanglish push-to-talk STT
  - **Sarvam 105B Conversations** (`POST /v2/chat/completions`, `json_object` + 2-shot) — structured proposal & 1-sentence onboarding extraction (never mutates state without user confirmation)
  - **Bulbul v3** (`POST /text-to-speech`) — cached on-click Tamil/Indian-language spoken explanations
  - **Mayura / Sarvam Translate** (`POST /translate`) — 10 Indian languages with bounded LRU cache
  - **Sarvam Document AI** (`POST /doc-ai/v1/job/parse`) — hostel mess menu / nutrition label scan into **ConfirmCard**
  - **Sarvam Dictate** (`POST /v2/dictate`) — clean voice dictation with custom Indian food/gym vocabulary (Onboarding & Mid-Workout Coach)
  - **Sarvam Prism** (`POST /v2/systemone`) — structured `pain_risk` / `intent_domain` / `urgency` safety triage gate
  - **Sarvam Token Factory** (`POST /v2/chat/completions`, open-weight `glm5.3-flash`) — grounded weekly Progress recap brief

---

## Sarvam AI Product Matrix

| Product | Status | Backend Client / Route | UI Entry Point | Fallback (`degraded_manual`) |
| :--- | :---: | :--- | :--- | :--- |
| **Sarvam 105B** | Live | `sarvam/llm.py`, `interpret/extraction.py`, `interpret/onboarding.py` | Living Plan parser & 1-Sentence Onboarding | Manual form entry |
| **Saaras v4** | Live | `sarvam/stt.py` · `POST /api/voice/transcribe` | Sticky `MicBar` push-to-talk | Text input |
| **Bulbul v3** | Live | `sarvam/tts.py` · `POST /api/tts` | Plan Diff `Listen`, Exercise Guide & Coach cues | On-screen text |
| **Mayura Translate** | Live | `sarvam/translate.py` · `POST /api/tts`, `/api/progress/recap` | Settings 10-language selector | Original English/Tamil text |
| **Document AI** | Live | `sarvam/doc_ai.py` · `POST /api/document/parse` | Nutrition → **Scan Menu / Label** | Quick food search / paste |
| **Dictate** | Live | `sarvam/dictate.py` · `POST /api/voice/dictate` | Onboarding **Dictate** & Train **Mid-Workout Coach** | Text input |
| **Sarvam Prism** | Live | `sarvam/prism.py` · `POST /api/triage/prism` | Train → **Mid-Workout Voice Coach** triage | Deterministic keyword triage |
| **Token Factory** | Live | `sarvam/token_factory.py` · `POST /api/progress/recap` | Progress → **Weekly Recap Brief** | Deterministic SQLite recap |
| **Content Studio** | Dashboard-only | *No public REST API on `docs.sarvam.ai`* | Not faked in code (manual dubbing optional) | — |

---

## Architecture

```text
Browser mic/text (Living Plan PWA — React/TS/Vite/Tailwind)
  → POST /api/voice/transcribe       [FastAPI → Saaras v4 STT]
  → Editable transcript
  → POST /api/interpret              [FastAPI → Sarvam 105B Conversations → Pydantic v2 → Food Resolver]
  → User Confirmation Card (never auto-committed)
  → POST /api/interpret/{id}/confirm [Atomic conditional UPDATE → append-only Events]
  → ContextSnapshot (canonical SHA-256 hash)
  → Deterministic Ripple Planner (R1–R11) → Plan Diff + Why Trace
  → POST /api/tts (on-click, cached) [FastAPI → Bulbul v3 TTS]
```

---

## Verified Status & Hardening Results (2026-12-25)

- **Swarm Audit & Security Hardening (`fix/audit-hardening` → `feat/exercise-visuals`):**
  - Completed a 4-reviewer + verifier read-only audit (**77 unique findings** identified and remediated across API/auth, DB concurrency, Sarvam/interpret, domain safety, and frontend UX).
  - HMAC-SHA256 signed session tokens + `RIPPLE_ENV` gating, per-user `UserFoodPriceOverride` table (preventing global price poisoning), atomic conditional `UPDATE` on `/confirm`, streaming 64 KB upload cap + MIME allowlist, SQLite `PRAGMA busy_timeout=5000` + single-init WAL, strict `ConstraintProposal` validation, expanded `R8` pain synonyms (`rotator cuff`, `lumbar`, `spine`, `hip`, `hamstring`, `achilles`, `calf`), `NaN`/`inf` readiness & calculator guards, canonical `snapshot_hash`, UTC date standardization, non-root `Dockerfile`, and security headers.
- **Automated suite (`pytest`):** **33 passed, 0 failed** (`27.15s`, Python 3.14) — consent grant/revoke/gate, idempotent confirm, cascade delete, NULL≠0, coverage %, incomplete-day gating, realistic dinner composition, compound split, Tamil aliases (`milk`, `அடை`, `சுண்டல்`, `whey`, `கடலை மிட்டாய்`), `R8` pain exclusion + non-dead-end alternatives (`landmine_press`, hip thrust/bridge), zero-equipment bodyweight workout, `R3` gym-closed swap + substitutes, `R1` honest time calc, 72h `recent_muscles` cutoff, constraint scope precedence, distinct-day promotion gating, determinism, cross-domain ripple, TTS SHA-256 cache, progress rollup.
- **Offline / `degraded_manual` check:** Verified (`SARVAM_API_KEY=""` → `sarvam_mode: "degraded_manual"`, planner rules `R3, R1, R7, R4, R5`, Nutrition, Exercise Visuals, and Progress all continue working).
- **Live 15-Utterance Tanglish Eval (`scripts/eval_tanglish.py`, 2026-12-25):**
  - Strict Pydantic v2 pass rate: **15/15 (100.0%)**
  - Field-level extraction accuracy (time/budget/gym/sleep/pain/clarification): **10/10 (100.0%)**
  - Deterministic food resolution rate: **14/14 (100.0%)**
  - Latency: **p50 490.5 ms** · **p95 934.9 ms**
- **Frontend build:** `tsc -b && vite build` clean (`dist/`, served single-origin by FastAPI at `/`).
- **Live Browser QA:** Verified `http://localhost:8000` across **Living Plan**, **Train**, **Progress**, **Settings**, and **Customize Library** with **0 console errors**, **43/43** loaded exercise images (including all 8 hero illustrations), uncropped 16:9 hero thumbnails, and working **Editorial Diagram / 2-Step Photo** toggle inside **How-To Drawer**.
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

### Deploy on Render (Blueprint — Single Origin Docker)
1. Push this repo to GitHub.
2. In [Render Dashboard](https://dashboard.render.com/), click **New + → Blueprint** and select `saranraj1/RIPPLE`.
3. Render automatically reads [render.yaml](render.yaml) (Docker runtime, health check `/api/health`, `RIPPLE_ENV=demo`, auto-generated `RIPPLE_SESSION_SECRET`).
4. Paste your **`SARVAM_API_KEY`** when prompted and click **Apply**.

### Deploy via Docker Manually
```powershell
docker build -t ripple-app .
docker run -p 8000:8000 -e RIPPLE_ENV=demo -e SARVAM_API_KEY="YOUR_KEY" ripple-app
```

---

## 3-Minute Demo Script (Synthetic Persona: Arun)

1. Open `/` → show Arun's **Living Plan** (baseline workout, dinner, readiness, `Synthetic demo` badge).
2. Click consent modal → accept Sarvam AI processing.
3. Speak or click `"Slept only 5 hours, legs romba sore. Today 30 minutes தான் இருக்கு, dinner-க்கு 70 rupees தான்."` → **Parse**.
4. Review **Confirm Input** card (extracted time/budget/sleep/soreness, `No pain flag detected.`) → **Confirm & Replan**.
5. Show **Plan Diff & Why** adapting **both** Workout (`R2` + `R1`) and Dinner (`R2` + `R4`) live from the same `snapshot_hash`.
6. Click **`▶ Listen · தமிழ்`** → Bulbul v3 spoken explanation (SQLite SHA-256 cached on replay).
7. *(15s safety beat)* Open **Train → Customize Library → Landmine Angled Press** → show the **45° angled Editorial Diagram**, **`R8` Shoulder-Safe Alternative** banner, **Editorial Diagram / 2-Step Photo** toggle, and **1-tap Tamil audio form cue**.
8. Tap **Gym open** → `R3` swaps gym movements to home-suitable alternatives live (and show per-exercise **Swap** in **Train**).
9. Open **Nutrition** → show lower-bound totals, mass coverage %, 7-day completeness, editable local mess/hostel prices, `Synthetic 7-day history` label, and **B12 / Vitamin D** marked `"Not assessable from food logs"`.

---

## Privacy, Safety & Limitations

- Voice/text is sent server-side to Sarvam AI (India data residency) only after explicit user consent.
- Demo user **Arun** uses clearly badged synthetic 7-day history.
- Nutrient data (`80` foods) carries `source_name: "IFCT_2017_USDA_cooked_est"` (cooked-dish estimates informed by IFCT 2017 / USDA). Reference values follow ICMR-NIN 2020 sedentary male RDAs (`protein_g: 60 g` prototype goal vs `54 g` sedentary RDA).
- Exercise heuristic `S(e)` is an experimental engineering heuristic, not validated physiology.
- Exercise pose photos (42/46) are sourced from public-domain `free-exercise-db` (Unlicense) and bundled offline alongside 8 custom Forest-Obsidian editorial diagrams.
- Food prices are approximate and per-user editable. RIPPLE never diagnoses deficiencies, prescribes supplements, or gives injury-rehab instructions.

---

## Documentation Index

[PRD.md](PRD.md) · [TRD.md](TRD.md) · [SPECS.md](SPECS.md) · [DESIGN.md](DESIGN.md) · [WORKFLOW.md](WORKFLOW.md) · [RIPPLE_5DAY_MASTER_PLAN.md](RIPPLE_5DAY_MASTER_PLAN.md) · [RIPPLE_PRODUCT_BASELINE.md](RIPPLE_PRODUCT_BASELINE.md) · [RIPPLE_ARCHITECTURE.md](RIPPLE_ARCHITECTURE.md) · [RIPPLE_SCOPE_AND_RISKS.md](RIPPLE_SCOPE_AND_RISKS.md) · [SARVAM_SPIKE_REPORT.md](SARVAM_SPIKE_REPORT.md)
