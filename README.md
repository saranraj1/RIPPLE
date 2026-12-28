# RIPPLE

Your day changes. Your fitness plan adapts.

[![Live on Render](https://img.shields.io/badge/Live-Render-46E3B7?style=flat-square&logo=render&logoColor=0c0c0b)](https://ripple-hj5b.onrender.com)
[![CI](https://github.com/saranraj1/RIPPLE/actions/workflows/ci.yml/badge.svg)](https://github.com/saranraj1/RIPPLE/actions/workflows/ci.yml)
[![Tests](https://img.shields.io/badge/pytest-138%20passed-8AB870?style=flat-square)](https://github.com/saranraj1/RIPPLE/actions)
[![Engine Eval](https://img.shields.io/badge/engine%20eval-50%2F50-E89A3C?style=flat-square)](scripts/eval_ripple_engine.py)
[![Languages](https://img.shields.io/badge/languages-10%20Indian-F2F0EC?style=flat-square)](https://ripple-hj5b.onrender.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](LICENSE)

<p align="center"><img src="docs/screenshots/mobile-showcase.jpg" alt="RIPPLE on mobile: welcome, living plan, train, nutrition, and profile" /></p>

[Open the live app](https://ripple-hj5b.onrender.com) · [Judge Demo Guide](docs/demo.md) · [Try it in 60 seconds](#try-it-in-60-seconds) · [Why RIPPLE matters](#why-ripple-matters) · [How Sarvam is used](#how-sarvam-is-used) · [Architecture](#architecture)

RIPPLE is a personal fitness system built for the Sarvam AI Year-End Hackathon (Track 02: Hit the Gym). It connects your sleep, pain, time, and Indian rupee food budget so one small update adjusts both your workout and meals safely.

Most New Year gym resolutions don't die on Day 1. They die on Day 9 — after a 5-hour-sleep night, a sore shoulder, and ₹70 left for dinner. RIPPLE is built for Day 9.

## On a bad day (5h sleep · shoulder hurts · ₹70 left)

| Situation | Typical AI fitness app | RIPPLE |
| :--- | :--- | :--- |
| **Workout** | Keeps pushing saved bench press and *"beat last week!"* | Protects your shoulder (`R8 > R11`) and trims load for low sleep |
| **Missing food data** | Guesses `0` or invents a deficiency | Stays **`Unknown`** and blocks fake claims (`R10`) |
| **Dinner** | ₹400 Western bowl or ignores your wallet | Fits **₹70** around hostel foods you can actually get |

<p align="center">
  <img src="docs/screenshots/ripple-explainer.gif" alt="RIPPLE 20-second concept explainer: Day 9, dual-domain ripple, NULL not equal to 0, and hostel mess add-ons" width="760" /><br />
  <sub><em>20s concept explainer</em></sub>
</p>

## Problem statement

You want to meet your nutrient goals and follow a sensible workout routine, while working inside tight money, time, and energy limits. You want maximum nutrition and real progress from the smallest possible budget. Most fitness apps ignore that reality: they give you rigid charts, separate diet from training, and break the moment you sleep badly or run low on cash.

## Meet Arun (our demo persona)

It is 7:30 PM in a Chennai hostel. Arun is 20, lives on ₹180 a day for food, and wants to build strength without calling home for extra money. Tonight he slept 5 hours, his legs are sore from yesterday, he only has 30 minutes before dinner closes, and he has ₹70 left.

He speaks one sentence into RIPPLE: *"Slept only 5 hours, legs romba sore. Today 30 minutes தான் இருக்கு, dinner-க்கு 70 rupees தான்."*

| Domain | Before his update | After he confirms |
| :--- | :--- | :--- |
| Readiness | Green (normal training day) | Amber (5 hours sleep, sore legs) |
| Workout | 60-minute baseline session | Compressed to fit 30 minutes, lower volume for leg recovery (`R2`, `R1`) |
| Dinner | Standard ₹120 budget ceiling | Re-ranked inside ₹70 with protein and recovery options (`R2`, `R4`) |
| State safety | Pending proposal only | Updated only after Arun clicks Confirm & Replan (`ConfirmCard`) |
| Explanation | Text summary | Inspectable diff plus optional cached Tamil audio playback (`Bulbul v3`) |

## What RIPPLE is, and what it is not

| What RIPPLE is | What RIPPLE is not |
| :--- | :--- |
| A living daily planner that adapts your workout and meals together | A static logbook or a rigid chart that breaks after one busy day |
| Maximum nutrition stretched from your real Indian rupee budget | Expensive imported meal plans built for Western grocery prices |
| Safety-first planning that protects you when something hurts | A guessing chatbot that pushes risky workouts anyway |
| Honest "Unknown" whenever food information is missing | A doctor, a diagnosis tool, or a source of fake deficiency claims |

## Why RIPPLE matters

Most people in Indian hostels and colleges quit fitness apps for three practical reasons.

- **Workout and diet tabs ignore each other.** Changing today's workout time or sleep leaves the meal plan untouched. RIPPLE routes readiness, time, budget, and pain through one shared context snapshot so both domains adjust together.
- **LLM-only fitness bots invent numbers and unsafe swaps.** A language model should not decide calories, sets, or pain exclusions. In RIPPLE, Sarvam handles language, voice, OCR, and triage. Deterministic Python rules (`R1` to `R11`) and strict Pydantic v2 validation (`extra="forbid"`) calculate nutrition and pick exercises. Pain (`R8`) always overrides user preferences (`R11`).
- **Generic apps waste the food you already paid for.** You already paid for hostel mess food. Snap the menu and RIPPLE suggests the cheapest protein add-on from your local prices instead of telling you to throw the meal away. Missing nutrients stay `NULL`, never `0`. B12 and Vitamin D stay marked not assessable from food logs.

## Early feedback & what we changed

- **What clicked:** Friends highlighted how adapting both **meal budget** and **time constraints** together feels practical for real days.
- **What we fixed from feedback:**
  - *Too much data on screen* → shifted to calm progressive disclosure (`Today's Move` + `Tonight's Meal` first, full day & reasoning behind a tap).
  - *Felt like a chatbot / unclear chatbox* → switched to 1-tap situation chips + voice primary, with `Type instead` tucked underneath.
  - *Needed profile control* → added an editable `Profile` tab (`PATCH /api/me/profile`) with live plan recalculation.
  - *Gym & UI polish* → restored `Arun` demo greeting, added readiness-aware `"Last time"` cues, guilt-free **`A → B → C`** rotation, sculpted obsidian-and-amber Front/Back **`MuscleMap`**, dedicated **`Hostel Kitchen`** (`No cooking` / `Kettle only` / `Full kitchen` + `No fridge` + **`Use what I have`** pantry builder), and a separate **`App display language`** toggle (`English UI + native voice` vs matching native UI + voice).

## Try it in 60 seconds

1. Open [ripple-hj5b.onrender.com](https://ripple-hj5b.onrender.com) and click **Try Arun's Demo** to load Arun (his synthetic 7-day history is clearly labeled).
2. Open the **What-If Simulator** from the Living Plan and click **`5h sleep · 30m · ₹60`**. Watch workout duration and dinner adapt together with zero database writes.
3. Click **`Hostel no-gym (R3)`** to see gym-only exercises swap to home options, or **`Veg recovery day`** to test vegetarian normalization.
4. Tap **`Type instead`** in the bottom dock and type **`Switch to Hindi`** or **`Switch to English`**. It switches languages immediately with zero LLM call.
5. Flag shoulder pain and confirm. `R8` forces conservative recovery and excludes aggravating exercises, even if a press movement is saved as a preferred exercise (`R11`).
6. Open **Nutrition** to inspect `NULL != 0` lower-bound totals, mass coverage %, the `R10` honesty gate on Gap Rescue, editable local food prices, and **Upload menu / label** for mess menu add-ons and nutrition labels.
7. Optional: accept Sarvam consent to parse Tanglish text/voice (`ConfirmCard` shows the real Sarvam 105B response latency when live) or click **Listen** for cached Tamil audio.

## Screens

<table>
  <tr>
    <td align="center" width="33%">
      <img src="docs/screenshots/mobile/01-welcome.png" alt="RIPPLE Welcome screen" width="220" /><br />
      <strong>Welcome</strong><br />
      <sub>Warm 3D + Tanglish</sub>
    </td>
    <td align="center" width="33%">
      <img src="docs/screenshots/mobile/02-living-plan.png" alt="RIPPLE Living Plan screen" width="220" /><br />
      <strong>Living Plan</strong><br />
      <sub>Workout &amp; dinner synced</sub>
    </td>
    <td align="center" width="33%">
      <img src="docs/screenshots/mobile/03-train.png" alt="RIPPLE Train screen" width="220" /><br />
      <strong>Train</strong><br />
      <sub>1-tap logging &amp; safety</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="33%">
      <img src="docs/screenshots/mobile/04-nutrition.png" alt="RIPPLE Nutrition screen" width="220" /><br />
      <strong>Nutrition</strong><br />
      <sub>₹180/day &amp; label scan</sub>
    </td>
    <td align="center" width="33%">
      <img src="docs/screenshots/mobile/05-progress.png" alt="RIPPLE Progress screen" width="220" /><br />
      <strong>Progress</strong><br />
      <sub>Real patterns, no guilt</sub>
    </td>
    <td align="center" width="33%">
      <img src="docs/screenshots/mobile/06-profile.png" alt="RIPPLE Profile screen" width="220" /><br />
      <strong>Profile</strong><br />
      <sub>Edit &amp; adapt live</sub>
    </td>
  </tr>
  <tr>
    <td align="center" colspan="3">
      <table align="center">
        <tr>
          <td align="center">
            <img src="docs/screenshots/mobile/07-hostel-kitchen.png" alt="RIPPLE Hostel Kitchen screen" width="220" /><br />
            <strong>Hostel Kitchen</strong><br />
            <sub>Kettle / no-fridge Mess Slip</sub>
          </td>
          <td align="center">
            <img src="docs/screenshots/mobile/08-muscle-map.png" alt="RIPPLE Muscle Map screen" width="220" /><br />
            <strong>Muscle Map</strong><br />
            <sub>R8 pain safety inspector</sub>
          </td>
        </tr>
      </table>
    </td>
  </tr>
</table>

**Allergen safety catch in Hostel Kitchen:** In **Use what I have**, adding *Roasted Peanuts* triggers an explicit warning against Arun's flagged nut allergy (*"Roasted Peanuts contains your flagged allergen: nuts."*) before logging.

<details>
<summary>Studio and companion proofs (Content Studio and Cowork)</summary>

| Sarvam Content Studio (Tanglish demo voiceover) | Sarvam Cowork (nutrition and safety research agent) |
| :---: | :---: |
| ![Sarvam Content Studio](docs/screenshots/content-studio-tts.png) | ![Sarvam Cowork](docs/screenshots/cowork-agent.png) |

</details>

## How Sarvam is used

One Tanglish voice update flows through RIPPLE like this. Voice and text leave the server only after user consent.

```mermaid
flowchart LR
    V["Saaras v4<br/>hears voice"] --> P["Prism<br/>checks pain risk"]
    P --> L["Sarvam 105B<br/>structured JSON"]
    L --> T["Transliterate<br/>food fallback"]
    T --> R["Plain Python<br/>R1-R11, NULL != 0"]
    R --> C["ConfirmCard<br/>user gate"]
    C --> M["Mayura<br/>translates"]
    M --> B["Bulbul v3<br/>speaks back"]
```

### Live in-app API

| Product | Module / Route | Job in RIPPLE | Fallback when off |
| :--- | :--- | :--- | :--- |
| Sarvam 105B | `sarvam/llm.py`, `interpret/extraction.py` | parses Tanglish updates into JSON | Manual form entry |
| Saaras v4 | `sarvam/stt.py`, `POST /api/voice/transcribe` | hears Tamil-English voice | Text input |
| Sarvam Prism | `sarvam/prism.py`, `POST /api/triage/prism` | checks pain risk and urgency | Keyword safety check |
| Transliterate | `sarvam/transliterate.py`, `POST /api/interpret` | converts Tamil script for food lookup | Fuzzy catalog match |
| Mayura Translate | `sarvam/translate.py`, `POST /api/tts` | translates replies in 10 languages | Original English/Tamil |
| Bulbul v3 | `sarvam/tts.py`, `POST /api/tts` | speaks summaries and cues (cached WAV) | On-screen text |
| Document AI | `sarvam/doc_ai.py`, `POST /api/document/parse` | reads menus and nutrition labels | Quick food search |
| Dictate | `sarvam/dictate.py`, `POST /api/voice/dictate` | captures workout and onboarding voice | Text input |
| Token Factory | `sarvam/token_factory.py`, `POST /api/progress/recap` | writes weekly recap (`glm5.3-flash`) | SQLite recap |
| Voice Agents (Samvaad) | `sarvam/voice_agent.py`, `/api/checkin/agent/*` | handles check-in call webhooks | In-app 3-turn loop |
| Managed Agents | `sarvam/managed_agent.py`, `POST /api/nutrition/ask-agent` | answers read-only food questions | Deterministic notice |

### Studio and companion proof

| Product | What it produced | Proof |
| :--- | :--- | :--- |
| Content Studio (`Bulbul v4 Flash`, 48 kHz) | 37.0s Tamil-English demo voiceover (`Kavya`, 494 chars) | [Screenshot](docs/screenshots/content-studio-tts.png) |
| Cowork (`ripple-nutrition-method`) | Companion agent backed by [read-only tool contract](docs/cowork-tool.md) (zero database writes) | [Screenshot](docs/screenshots/cowork-agent.png) |

**Checked for real, not just mocked:** [`scripts/sarvam_live_check.py`](scripts/sarvam_live_check.py) hits each configured module directly (reusing Bulbul v3's fresh WAV in memory to test Saaras v4 and Dictate) and writes [`sarvam_live_check.json`](docs/evals/sarvam_live_check.json) with zero secrets logged. Latest local run (with Pillow installed): **9/11** passed live (`105B` 541.4 ms, `Prism` 109.1 ms, `Mayura` 713.3 ms, `Transliterate` 647.7 ms, `Bulbul v3` 800.4 ms, `Saaras v4` 209.1 ms, `Dictate` 307.6 ms, `Token Factory` 506.9 ms, `Managed Agent` 6722.0 ms); **1** error (`Document AI`: `SarvamUnavailableError`, *"completed but extracted no readable text"* on synthetic PNG, 2166.5 ms); **1** skipped honestly (`Voice Agents`: external webhook flow).

## Architecture

```mermaid
flowchart TD
    subgraph Client["Living Plan PWA — Warm Chalk & Graphite v4.1 (React · TS · Vite · Tailwind)"]
        UI["Voice / Text / Camera / Check-In Call"]
        SIM["What-If Simulator Drawer (Read-Only Presets)"]
        CC["ConfirmCard (User Gate + Live Latency Chip)"]
        VIEW["Living Plan · Nutrition · Hostel Kitchen · Train · Progress"]
    end

    subgraph Sarvam["Sarvam AI Layer (Server-Side, Consented)"]
        STT["Saaras v4 (Codemix STT)"]
        DIC["Dictate (Indian Vocab)"]
        DOC["Document AI (Menu / Label OCR)"]
        LLM["Sarvam 105B (JSON Proposal)"]
        PRI["Sarvam Prism (Safety Triage)"]
        TRN["Mayura Translate (10 Languages)"]
        TTS["Bulbul v3 / Voice Clone (Cached WAV)"]
        TF["Token Factory (Weekly Recap)"]
    end

    subgraph Core["Deterministic Python Core (FastAPI · SQLAlchemy)"]
        VAL["Pydantic v2 (extra=forbid) + Food Resolver"]
        EVT["Append-Only Event Log (UTC Stored, IST Bucketed)"]
        SNAP["ContextSnapshot (SHA-256 Hash)"]
        PLAN["Ripple Planner (R1-R11, NULL != 0)"]
        GAP["Nutrient Gap Rescue (R10 Gated)"]
        MEM["Adaptive Memory (Promotions >=3/14d)"]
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
    SIM -. "POST /api/plan/simulate (Zero Writes)" .-> PLAN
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

### Rule precedence (`R1` to `R11`)

| Priority | Rule | Trigger and deterministic effect |
| :---: | :---: | :--- |
| 1 | `R8` | Active pain flag excludes risk-tagged exercises (overrides `R11`) and forces conservative recovery |
| 2 | `R10` | Fewer than 4 complete food days in 7d suppresses low-intake deficiency claims |
| 3 | `R2` | Amber or red readiness lowers training load and prioritizes recovery dinner |
| 4 | `R3` | `gym_ok=false` swaps gym-only movements for home-suitable alternatives |
| 5 | `R9` | Missed previous workout adds zero compensatory volume |
| 6 | `R11` | Preferred exercises are honored unless overridden by `R8`, `R2`, or `R3` |
| 7 | `R1` | `time_min < 60` (non-red) compresses sets and accessories (supersets at `<= 30 min`) |
| 8 | `R7` / `R4` / `R5`-`R6` | Boosts low-intake nutrients (when `R10` allows), enforces ₹180 (`45/65/70`) budget ceiling, and aligns meal timing |

## Design and exercise guidance

The interface uses the Warm Chalk & Graphite `v4.1` system (`#111110` canvas, `#181816` surface, `#22221F` elevated, `#F2F0EC` ink, `#E89A3C` amber accent), `Plus Jakarta Sans` and `Noto Sans Tamil`, and a 5-item mobile bottom tab bar.

All 46 exercises ship offline guidance: 8 custom dark-mode editorial vector illustrations (`bb_bench`, `landmine_press`, `goblet_squat`, `db_row`, `push_up`, `glute_bridge`, `plank`, `bird_dog`) and 42 public-domain 2-frame pose pairs (`free-exercise-db`, Unlicense) with Start/Peak crossfade and an interactive drawer offering numbered cues, `R8` override notes, and on-click Tamil audio cues via Bulbul v3.

## Verified tests and evaluations

See [.agent/memory/CURRENT_STATUS.md](.agent/memory/CURRENT_STATUS.md) for the latest status log (including the 54-file audit remediation in `6a7a995` and CI isolation fix in `adea181`).

### Deterministic engine eval (`scripts/eval_ripple_engine.py`, `n=50`)

Runs with zero mocks against a fresh temporary SQLite database seeded with all 83 foods and 46 exercises:

| Category | Passed | What is checked |
| :--- | :---: | :--- |
| Safety and word-boundary pain traps (`R8`) | 17 / 17 | `"disc"` does not match `"discomfort"`; unmapped regions (`arm discomfort`, `jaw discomfort`) fail safe |
| Diet normalization and allergens | 12 / 12 | `"veg"` normalizes to `"vegetarian"`; unknown diets fail closed |
| Rule precedence (`R1` to `R11`) | 6 / 6 | `R8 > R11`, `R8` before `R10`, `R1 + R2 + R4` dual-domain ripple, `R3` home swap, `R9` no makeup volume |
| Epistemic honesty (`R10`, `NULL != 0`) | 4 / 4 | `< 4` complete days gated; B12/Vit D non-assessable; empty days return `None`, not `0` |
| Per-user price overrides | 2 / 2 | `UserFoodPriceOverride` reflected in both daily totals and meal recommendations |
| Determinism and catalog integrity | 4 / 4 | Canonical SHA-256 `snapshot_hash`, identical `plan_day` output, `equipment` scope priority |
| Boundary resilience | 4 / 4 | Negative and `NaN` budgets, malformed readiness (`inf`/strings), hard allergen exclusion |
| Onboarding validation | 1 / 1 | `age >= 14` aligned with Mifflin-St Jeor energy calculation |
| **Total** | **50 / 50 (100.0%)** | Completed in `3.79 s` |

Reproduce locally:

```powershell
cd backend
.\.venv\Scripts\python.exe ..\scripts\eval_ripple_engine.py
```

### Tanglish / Tamil / English extraction eval (`scripts/eval_tanglish.py`, `n=15`)

| Metric | Result | Notes |
| :--- | :---: | :--- |
| Pydantic v2 schema validation | 15 / 15 (100.0%) | Strict `extra="forbid"`, `allow_inf_nan=False` |
| Extracted field accuracy | 10 / 10 (100.0%) | Time, budget, sleep, soreness, pain flags |
| Food resolution rate | 14 / 14 (100.0%) | Exact, RapidFuzz, and Tamil-to-Latin fallback |
| End-to-end latency | p50: 490.5 ms, p95: 934.9 ms | Live Sarvam 105B JSON-object mode |

*Sample-size note: `eval_tanglish.py` (`n=15` utterances in `scripts/smoke_out/eval_tanglish_results.json`) is a small regression baseline rather than a large-scale benchmark. `eval_ripple_engine.py` (`n=50`) covers the deterministic safety and planning core.*

### Runtime verification

- Backend `pytest`: **138 passed, 0 failed** (1 `StarletteDeprecationWarning` from `httpx`/`testclient`).
- Frontend build: `tsc -b && vite build` clean (`0` TypeScript errors).
- GitHub Actions CI: all 3 jobs green (`Backend Tests`, `Frontend Typecheck & Build`, `Docker Image Build Check`).
- Live deployment: `https://ripple-hj5b.onrender.com/api/health` returned `{"status": "ok", "sarvam_mode": "live"}`.

## Privacy, safety, and limits

- Voice and text go to Sarvam AI only after explicit user consent.
- Demo user Arun uses clearly badged synthetic 7-day history.
- Nutrient data (83 foods) uses `source_name: "IFCT_2017_USDA_cooked_est"` (cooked-dish estimates informed by IFCT 2017 and USDA) with 54 honest `NULL` nutrient cells preserved. Reference values follow ICMR-NIN 2020 sedentary male RDAs (`protein_g: 60 g` prototype goal vs `54 g` sedentary RDA).
- Exercise score `S(e)` is an experimental heuristic, not validated physiology.
- Exercise pose photos (42/46) come from public-domain `free-exercise-db` (Unlicense), bundled offline alongside 8 custom editorial vector diagrams.
- Food prices are approximate and per-user editable. RIPPLE does not diagnose deficiencies, prescribe supplements, or provide injury rehabilitation.

## Run locally

```powershell
# 1. Configure API key (never commit .env)
Copy-Item .env.example .env

# 2. Seed and start backend (serves built frontend single-origin at /)
cd backend
.\.venv\Scripts\python.exe -m app.db.seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# 3. Optional frontend dev server
cd ..\frontend
npm run dev
```

### Deploy on Render

1. Open [Render Dashboard](https://dashboard.render.com/), choose **New + -> Blueprint**, and select `saranraj1/RIPPLE`.
2. Render reads [render.yaml](render.yaml) (Docker runtime, managed PostgreSQL `ripple-db`, health check `/api/health`, `RIPPLE_ENV=production`, `RIPPLE_ENABLE_DEMO=true`, auto-generated `RIPPLE_SESSION_SECRET`).
3. Add `SARVAM_API_KEY` when prompted and click **Apply**.

### Deploy with Docker

```powershell
docker build -t ripple-app .
docker run -p 8000:8000 -e RIPPLE_ENV=production -e RIPPLE_ENABLE_DEMO=true -e RIPPLE_SESSION_SECRET="CHANGE_ME_AT_LEAST_32_CHARS" -e SARVAM_API_KEY="YOUR_KEY" ripple-app
```

## Documentation index

- Current status: [.agent/memory/CURRENT_STATUS.md](.agent/memory/CURRENT_STATUS.md)
- Design system: [DESIGN.md](DESIGN.md)
- Archive: [docs/archive/](docs/archive/README.md) ([PRD](docs/archive/PRD.md), [TRD](docs/archive/TRD.md), [SPECS](docs/archive/SPECS.md), [WORKFLOW](docs/archive/WORKFLOW.md), [Baseline](docs/archive/RIPPLE_PRODUCT_BASELINE.md), [Architecture](docs/archive/RIPPLE_ARCHITECTURE.md), [Risks](docs/archive/RIPPLE_SCOPE_AND_RISKS.md), [Sarvam Spike](docs/archive/SARVAM_SPIKE_REPORT.md))
