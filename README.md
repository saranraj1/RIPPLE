# RIPPLE

**Your day changes. Your fitness plan adapts.**

[![CI](https://github.com/saranraj1/RIPPLE/actions/workflows/ci.yml/badge.svg)](https://github.com/saranraj1/RIPPLE/actions/workflows/ci.yml)

**Live App:** https://ripple-hj5b.onrender.com (`status: ok`, `sarvam_mode: live`) · **10 In-App API Sarvam Modules + 2 Studio/Companion Proofs** · **10 Indian Languages** · **82/82 Tests · 50/50 Engine Eval · CI Green**

> **Judge Fast-Track (60 Seconds):**
> 1. **Open Live App:** [ripple-hj5b.onrender.com](https://ripple-hj5b.onrender.com) → click **Try Demo (`Arun`)** (synthetic 7-day history clearly badged).
> 2. **Try Dual-Domain Ripple:** Open **What-If Simulator** → click **`5h sleep · 30m · ₹60`** (zero DB writes) to watch **both** workout and dinner adapt from one `ContextSnapshot` SHA-256 hash.
> 3. **Verify Safety & Honesty:** Flag shoulder pain (`R8` overrides `R11` preferred bench press), open **Nutrition** (`NULL != 0`, `B12/Vit D` never falsely diagnosed, `₹180/day` hostel split), or reproduce locally via `scripts/eval_ripple_engine.py` (`50/50`, `3.8s`).

RIPPLE is an adaptive, context-aware personal fitness intelligence system built for the **Sarvam AI Year-End Hackathon (Track 02: Hit the Gym)**. It coordinates nutrition, exercise, and recovery through one evolving `ContextSnapshot` and speaks natural Tamil-English (Tanglish).

> **Engineering Principle:** Sarvam understands and communicates. Deterministic engines calculate and decide. The context engine remembers. The Ripple planner coordinates. The user remains in control.

---

![RIPPLE Intro Animation](docs/screenshots/ripple-demo.gif)

## Screenshots (Live Build)

| Living Plan & Full-Day Meals (`₹180` Split) | Tamil Check-In Call Voice Agent | Nutrient Gap Rescue & 7-Day Completeness |
| :---: | :---: | :---: |
| ![Living Plan](docs/screenshots/living-plan.png) | ![Check-In Call](docs/screenshots/checkin-call.png) | ![Nutrition](docs/screenshots/nutrition-log.png) |

---

## Why RIPPLE ≠ Typical Fitness AI

| Typical Fitness AI / Tracker | RIPPLE |
| :--- | :--- |
| Separate **Workout** & **Diet** tabs that don't talk to each other | **Cross-domain causal rippling:** one sentence (*"5h sleep, legs sore, 30 min, ₹70 dinner"*) bends **both** workout and meal plan from one `ContextSnapshot` SHA-256 hash |
| LLM writes calories, workouts & DB state directly (hallucinations, unsafe swaps) | **AI understands, deterministic Python decides:** 13 Sarvam products handle voice, OCR, transliteration, triage, research & speech; Pydantic v2 (`extra="forbid"`), `ConfirmCard` (`Explicit` / `Interpreted` / `Clarify`), and rules **`R1–R11`** control every mutation — **pain (`R8`) always overrides preferences (`R11`)** |
| Treats missing logs/nutrients as `0` and assumes Western meal prices | **Epistemic honesty + India reality:** `NULL ≠ 0` (today's mass coverage % kept separate from 7d logging completeness), B12/Vit D never falsely diagnosed, and **`₹180/day` (`₹45 / ₹65 / ₹70`) hostel/mess optimization** with editable local prices |

---

## Key Capabilities

- **Cross-Domain Ripple Planning (`R1`–`R11`):** A single update (e.g., 5 hrs sleep, legs sore, 30 min available, ₹70 dinner budget) causally adapts **both** today's workout and dinner priorities from the same deterministic `snapshot_hash`. Includes inline **click-to-edit Time & Dinner Budget popovers** and an inline **`Clear pain`** action directly inside `Red Readiness` on `Living Plan`.
- **What-If Ripple Impact Simulator (Read-Only Dry Run):** `POST /api/plan/simulate` clones the user's `ContextSnapshot` in memory and previews changes across **Workout time**, **Dinner budget**, **Gym access**, **Sleep duration**, and **Diet type** with **zero database writes** — showing live `Readiness`, `Workout`, `Dinner`, preserved constraints, and triggered rules before optionally applying time/budget/gym caps to today.
- **Nutrient Gap Rescue (`GET /api/nutrition/gap-rescue`):** Strictly honesty-gated by `R10` (`≥ 4` complete days & `≥ 80%` mass coverage). Surfaces low-intake nutrients (e.g., Protein, Fibre, Iron) alongside affordable, diet- and allergen-safe South Indian/hostel rescues ranked by nutrient value per rupee, showing serving sizes, `+unit (% daily ref)`, `≈₹` cost, `X/80 foods tracked` uncertainty notes, and 1-tap **`+ Log`**.
- **Adaptive Memory & Preferences (`GET /api/memory`, `POST /api/memory/preference/clear`):** Lives inside **Progress**, clearly separating **`Stated by you`** (explicit defaults & preferred exercises with `Reset` / remove) from **`Observed patterns (14d)`** (deterministic `≥ 3` repeats in 14 days with `Make default` / `Dismiss` / `Restore` and feedback counts). Includes an explicit, clearly labeled **`Load 5-day sample log`** (`POST /api/demo/seed-5d`) helper for instant hackathon demos.
- **Warm Chalk & Graphite Design System (`v4.1`):** Anti-AI-slop, calm athletic interface (`#111110` canvas, `#181816` surface, `#22221F` elevated, `#F2F0EC` ink, restrained `#E89A3C` signal amber), upright `Plus Jakarta Sans` + `Noto Sans Tamil`, `6px` compact geometry with a `rounded-full` composer, subtle monochrome `RippleWaves` contour motif, `Show reasoning` toggle (OFF by default to keep raw rule hashes and model names out of everyday coaching copy), and a 5-item fixed mobile bottom tab bar (`390×844` zero horizontal scroll).
- **Hero Plan Diff + Why Trace:** Inspect what changed, what stayed unchanged, which rule fired, and the exact inputs/provenance — generated deterministically, never hardcoded.
- **Hybrid Exercise Visual Guidance (46 Exercises, 100% Offline):**
  - **8 bespoke dark-mode editorial hero illustrations** (`bb_bench`, `landmine_press`, `goblet_squat`, `db_row`, `push_up`, `glute_bridge`, `plank`, `bird_dog`) rendered natively in `#EAD8B7` champagne-sand and `#8AB870` sage green.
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
  - **In-App Check-In Call Voice Agent** (`POST /api/checkin/turn`, `POST /api/checkin/complete`) — 3-turn `Saaras v4` codemix → `Prism` → `Mayura` → `Bulbul v3` → `105B` check-in handing off strictly to **ConfirmCard** (never mutates DB directly)
- **Full-Day Meals & Budget (`₹180` Default):** Slot-aware `Breakfast (₹45) · Lunch (₹65) · Dinner (₹70)` planning with cross-slot variety, backward-compatible `plan["dinner"]`, explicit `Today · X% mass covered` vs `7d:` status labeling, and live dinner budget adaptation.

---

## Sarvam AI Product Matrix

| Product | Status | Backend Client / Route | UI Entry Point | Fallback (`degraded_manual`) |
| :--- | :---: | :--- | :--- | :--- |
| **Sarvam 105B** | Live | `sarvam/llm.py`, `interpret/extraction.py`, `interpret/onboarding.py` | Living Plan parser & 1-Sentence Onboarding | Manual form entry |
| **Saaras v4** | Live | `sarvam/stt.py` · `POST /api/voice/transcribe` | Sticky `MicBar` push-to-talk | Text input |
| **Bulbul v3** | Live | `sarvam/tts.py` · `POST /api/tts` | Plan Diff `Listen`, Exercise Guide & Coach cues (optional **Instant Voice Cloning** via `SARVAM_CLONED_VOICE_ID` → `/voices/clone`) | On-screen text / `bulbul:v3` fallback |
| **Mayura Translate** | Live | `sarvam/translate.py` · `POST /api/tts`, `/api/progress/recap` | Settings 10-language selector | Original English/Tamil text |
| **Transliterate** | Live | `sarvam/transliterate.py` · `POST /api/interpret` (food-match fallback) | Tanglish / Tamil meal logging & food resolution | Exact + RapidFuzz catalog match |
| **Document AI** | Live | `sarvam/doc_ai.py` · `POST /api/document/parse` | Nutrition → **Scan Menu / Label** | Quick food search / paste |
| **Dictate** | Live | `sarvam/dictate.py` · `POST /api/voice/dictate` | Onboarding **Dictate** & Train **Mid-Workout Coach** | Text input |
| **Sarvam Prism** | Live | `sarvam/prism.py` · `POST /api/triage/prism` | Train → **Mid-Workout Voice Coach** triage | Deterministic keyword triage |
| **Token Factory** | Live | `sarvam/token_factory.py` · `POST /api/progress/recap` | Progress → **Weekly Recap Brief** | Deterministic SQLite recap |
| **Voice Agents (Samvaad)** | Live | `sarvam/voice_agent.py` · `GET /api/checkin/agent/status`, `GET /api/checkin/agent/interactions`, `POST /api/checkin/agent/webhook` | Check-In Call (`+918064277186` live line, `Arun`, EN / தமிழ் / हि; `HMAC-SHA256` webhook → `pending` `Interpretation`) | In-app 3-turn Saaras v4 / Bulbul v3 loop |
| **Content Studio** | Live (Studio) | Indus Studio dashboard (`Text to Speech` · `Bulbul v4 Flash`, **48 kHz**) | 37.0s Tamil-English demo voiceover (**Kavya**, 494 chars) — [proof](docs/screenshots/content-studio-tts.png) | On-screen captions / demo script |
| **Cowork** | Live (Studio / Cowork) | Indus Cowork Work Agent (`ripple` · **RIPPLE Nutrition & Safety Research Agent**, skill `ripple-nutrition-method`, KB: `README.md`, `foods_seed.json`, `DOC-20220614-WA0002_-1.pdf`) | Research & safety check enforcing `NULL != 0`, `R10` honesty gate, B12/Vit D limits, `₹180/day` (`₹45 / ₹65 / ₹70`) split & diet/allergen safety — [proof](docs/screenshots/cowork-agent.png) | In-app deterministic planner & Gap Rescue |
| **Managed Agents** | Live | `sarvam/managed_agent.py` · `POST /api/nutrition/ask-agent` (`ripple-nutrition-safety`, `01MARP9XMYK3Z1MQRSTA02D7JY`, `chat.sarvamclaw.sarvam.ai/v1/conversations` + `/v1/responses`) | Nutrition → **Ask Nutrition & Safety Agent** (read-only advisory SSE Q&A, zero DB writes) | Deterministic Gap Rescue & manual notice |

| Content Studio (Tanglish Demo Voiceover) | Cowork (RIPPLE Nutrition & Safety Research Agent) |
| :---: | :---: |
| ![Sarvam Content Studio — RIPPLE Tanglish Demo Voiceover](docs/screenshots/content-studio-tts.png) | ![Sarvam Cowork — RIPPLE Nutrition & Safety Research Agent](docs/screenshots/cowork-agent.png) |

---

## Architecture

```mermaid
flowchart TD
    subgraph Client["Living Plan PWA — Warm Chalk & Graphite v4.1 (React · TS · Vite · Tailwind)"]
        UI["Voice / Text / Camera / Check-In Call"]
        SIM_UI["What-If Simulator Drawer (Read-Only)"]
        CC["ConfirmCard (User Gate — Never Auto-Committed)"]
        VIEW["Living Plan · Nutrition + Gap Rescue · Train · Progress + Adaptive Memory"]
    end

    subgraph Sarvam["Sarvam AI Layer (Server-Side, Consented)"]
        STT["Saaras v4 — Codemix STT"]
        DIC["Dictate — Indian Vocab"]
        DOC["Document AI — Menu / Label OCR"]
        LLM["Sarvam 105B — JSON Proposal"]
        PRI["Sarvam Prism — Pain / Urgency Triage"]
        TRN["Mayura Translate — 10 Languages"]
        TTS["Bulbul v3 / Voice Clone — Cached WAV"]
        TF["Token Factory — Weekly Recap Brief"]
    end

    subgraph Core["Deterministic Python Core (FastAPI · SQLAlchemy)"]
        VAL["Pydantic v2 Validation (extra=forbid) + Food Resolver"]
        EVT["Append-Only Event Log (UTC Stored · IST Bucketed)"]
        SNAP["ContextSnapshot (Canonical SHA-256 Hash)"]
        PLAN["Ripple Planner (R1–R11 · NULL != 0)"]
        GAP["Nutrient Gap Rescue (R10 Gated · Value / ₹)"]
        MEM["Adaptive Memory (Promotions ≥3/14d + Feedback)"]
        DB[("SQLite WAL / PostgreSQL")]
    end

    UI --> STT
    UI --> DIC
    UI --> DOC
    UI --> PRI
    STT --> LLM
    DIC --> LLM
    DOC --> LLM
    LLM --> VAL
    VAL --> CC
    CC -- "Atomic Conditional UPDATE" --> EVT
    EVT --> DB
    DB --> SNAP
    SNAP --> PLAN
    SIM_UI -. "POST /api/plan/simulate (Zero Writes)" .-> PLAN
    PLAN --> VIEW
    DB --> GAP
    GAP --> VIEW
    DB --> MEM
    MEM --> VIEW
    PLAN --> TF
    VIEW -- "On-Click" --> TRN
    TRN --> TTS
    TTS --> DB
```

### Deterministic Rule Precedence (`R1–R11`)

| Priority | Rule | Trigger → Deterministic Effect |
| :---: | :---: | :--- |
| 1 | **R8** | Active pain flag → exclude risk-tagged moves (**overrides `R11`**); conservative RED recovery |
| 2 | **R10** | `< 4` complete food days in 7d (per-day coverage gated) → suppress low-intake claims |
| 3 | **R2** | AMBER/RED readiness → reduce volume/fatigue + prioritize protein/calcium recovery dinner |
| 4 | **R3** | `gym_ok=false` → swap gym-only moves for home-suitable equivalents |
| 5 | **R9** | Missed previous workout → zero compensatory volume |
| 6 | **R11** | Preferred exercises → honors picks; transparently explains `R8`/`R2`/`R3` overrides |
| 7 | **R1** | `time_min < 60` (non-RED) → compress sets/accessories (+ supersets when `<= 30 min`) |
| 8 | **R7 / R4 / R5–R6** | Low-intake boost (`>= 4` valid days), `₹180` (`45/65/70`) budget ceiling, workout/rest meal timing |

---

## Verified Status, Eval & Hardening Results (2026-12-26)

See [.agent/memory/CURRENT_STATUS.md](.agent/memory/CURRENT_STATUS.md) for the single authoritative status record (release tag `v1.0` + full-stack audit remediation **`6a7a995`** + CI fix **`adea181`**).

### Deterministic Safety, Rule-Precedence & Integrity Eval (`scripts/eval_ripple_engine.py`, `n=50`)

Runs zero-mock against a fresh temporary SQLite DB seeded with all **80 foods** and **46 exercises**:

| Category | Result | What It Verifies |
| :--- | :---: | :--- |
| **Safety & Pain Word-Boundaries (`R8`)** | **17 / 17** | `"disc"` never falsely matches `"discomfort"`; unmapped regions (`arm discomfort`, `jaw discomfort`) fail safe |
| **Diet Normalization & Allergens** | **12 / 12** | `"veg"` → `"vegetarian"` across onboarding/meals/gap rescue; unknown diets fail closed |
| **Rule Precedence (`R1`–`R11`)** | **6 / 6** | `R8 > R11` pain override, `R8` before `R10`, `R1+R2+R4` dual-domain ripple, `R3` home swap, `R9` no makeup volume |
| **Epistemic Honesty (`R10`, `NULL != 0`)** | **4 / 4** | `< 4` complete days gated; B12/Vit D never diagnosed; empty days return `None`, never `0` |
| **Per-User Price Overrides** | **2 / 2** | `UserFoodPriceOverride` reflected live in both daily nutrition totals and meal recommendations |
| **Determinism & Catalog Integrity** | **4 / 4** | Canonical SHA-256 `snapshot_hash`, identical `plan_day` output, `equipment` scope-priority provenance |
| **Input & Boundary Resilience** | **4 / 4** | Negative/`NaN` budgets, malformed readiness (`inf`/strings), hard allergen exclusion |
| **Onboarding Validation** | **1 / 1** | `age >= 14` aligned with Mifflin-St Jeor energy math |
| **Total** | **50 / 50 (100.0%)** | Completed in **3.8 s** |

### Tanglish / Tamil / English Extraction Eval (`scripts/eval_tanglish.py`, `n=15`)

| Metric | Result | Notes |
| :--- | :---: | :--- |
| **Pydantic v2 Schema Validation** | **15 / 15 (100.0%)** | Strict `extra="forbid"`, `allow_inf_nan=False` |
| **Extracted Field Accuracy** | **10 / 10 (100.0%)** | Time, budget, sleep, soreness, pain flags |
| **Food Resolution Rate** | **14 / 14 (100.0%)** | Exact + RapidFuzz + Tamil→Latin fallback |
| **End-to-End Latency** | **p50: 490.5 ms · p95: 934.9 ms** | Live Sarvam 105B JSON-object mode |

*Epistemic note: `eval_tanglish.py` (`n=15` live LLM utterances in [eval_tanglish_results.json](scripts/smoke_out/eval_tanglish_results.json)) is a small baseline check; `eval_ripple_engine.py` (`n=50`) covers the deterministic safety and planner core.*

- **Full-Stack Audit Remediation (`6a7a995`, 54 files) + CI Fix (`adea181`):** Fixed `"veg"` → `"vegetarian"` across onboarding/API/planner/UI, wired `UserFoodPriceOverride` into `calculator.py` & `recommendations.py`, switched `safety.py` to word-boundary regex, enforced `pain_risk` key validation & clamping in `prism.py`, restricted non-idempotent `POST` retries in `client.py`, added `doc_ai.py` recursion cap + exponential backoff, added `voice_agent.py` `NaN` timestamp replay guard, gated `POST /demo/seed-5d` by `settings.enable_demo`, hardened `config.py` production secret/CORS checks & LRU-capped rate limits, added `conftest.py` rate-limit bucket isolation for fast CI runners, fixed frontend logout state reset, global `401` handler, batch meal logging, `OnboardingModal` mic cleanup on close, and `ExerciseGuideDrawer` TTS state reset.
- **Automated suite (`pytest`) & CI:** **82 passed, 0 failed** (1 `StarletteDeprecationWarning` on `httpx`/`testclient`); GitHub Actions **CI `#14` (`adea181`)** green across `Backend Tests (Python 3.11)`, `Frontend Typecheck & Build (Node 20)`, and `Docker Image Build Check`.
- **Live Render Health:** `https://ripple-hj5b.onrender.com/api/health` verified `{"status": "ok", "sarvam_mode": "live"}`.
- **Offline / `degraded_manual` check:** Verified (`SARVAM_API_KEY=""` → `sarvam_mode: "degraded_manual"`, planner, Nutrition, Exercise Visuals, and Progress all continue working).
- **Datasets verified:** **80 foods** (`IFCT_2017_USDA_cooked_est`, `0` missing source/version, `54` honest `NULL` nutrient cells) and **46 exercises**.
- **Frontend build:** `tsc -b && vite build` clean (`0` TS errors, `dist/` served single-origin by FastAPI at `/`).
- **Logging privacy scan:** Clean — no API keys, voice transcripts, or body metrics logged.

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
3. Render automatically reads [render.yaml](render.yaml) (Docker runtime, managed Postgres `ripple-db` wired to `DATABASE_URL`, health check `/api/health`, `RIPPLE_ENV=production`, `RIPPLE_ENABLE_DEMO=true`, auto-generated `RIPPLE_SESSION_SECRET`).
4. Paste your **`SARVAM_API_KEY`** when prompted and click **Apply**.

### Deploy via Docker Manually
```powershell
docker build -t ripple-app .
docker run -p 8000:8000 -e RIPPLE_ENV=production -e RIPPLE_ENABLE_DEMO=true -e RIPPLE_SESSION_SECRET="CHANGE_ME" -e SARVAM_API_KEY="YOUR_KEY" ripple-app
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

- **Authoritative Status:** [.agent/memory/CURRENT_STATUS.md](.agent/memory/CURRENT_STATUS.md) · **Design System:** [DESIGN.md](DESIGN.md)
- **Historical Planning & Spike Archive:** [docs/archive/](docs/archive/README.md) ([PRD](docs/archive/PRD.md) · [TRD](docs/archive/TRD.md) · [SPECS](docs/archive/SPECS.md) · [WORKFLOW](docs/archive/WORKFLOW.md) · [5-Day Plan](docs/archive/RIPPLE_5DAY_MASTER_PLAN.md) · [Baseline](docs/archive/RIPPLE_PRODUCT_BASELINE.md) · [Architecture](docs/archive/RIPPLE_ARCHITECTURE.md) · [Risks](docs/archive/RIPPLE_SCOPE_AND_RISKS.md) · [Sarvam Spike](docs/archive/SARVAM_SPIKE_REPORT.md))
