# RIPPLE

**Your day changes. Your fitness plan adapts.**

RIPPLE is an adaptive, context-aware personal fitness intelligence system built for the **Sarvam AI Year-End Hackathon (Track 02: Hit the Gym)**. It coordinates nutrition, exercise, and recovery through one evolving `ContextSnapshot` and speaks natural Tamil-English (Tanglish).

> **Engineering Principle:** Sarvam understands and communicates. Deterministic engines calculate and decide. The context engine remembers. The Ripple planner coordinates. The user remains in control.

---

## Key Capabilities

- **Cross-Domain Ripple Planning (`R1`–`R10`):** A single update (e.g., 5 hrs sleep, 30 min available, ₹70 dinner budget) causally adapts **both** today's workout and dinner priorities from the same snapshot.
- **Hero Plan Diff + Why Trace:** Inspect what changed, what stayed unchanged, which rule fired, and the exact inputs/provenance — generated deterministically, never hardcoded.
- **Epistemically Honest Nutrition:** `NULL` stays `NULL` (never zero), lower-bound totals with mass-based data coverage %, explicit incomplete-day states, and B12/Vitamin D marked `"Not assessable from food logs"`.
- **Tamil-English Voice Loop (Server-Side Sarvam AI):**
  - **Saaras v4** (`POST /speech-to-text`, `mode="codemix"`) — Tanglish push-to-talk STT
  - **Sarvam 105B Conversations** (`POST /v2/chat/completions`, `json_object` + few-shot) — structured proposal extraction (never mutates state without user confirmation)
  - **Bulbul v3** (`POST /text-to-speech`) — cached on-click Tamil spoken explanation of the Plan Diff
  - **Transliterate** (`POST /transliterate`) — lazy cached fallback for food alias matching

---

## Architecture

```text
Browser mic/text (Living Plan UI — React/TS/Vite/Tailwind)
  → POST /api/voice/transcribe      [FastAPI → Saaras v4 STT]
  → Editable transcript
  → POST /api/interpret             [FastAPI → Sarvam 105B Conversations → Pydantic v2 → Food Resolver]
  → User Confirmation Card (never auto-committed)
  → POST /api/interpret/{id}/confirm
  → Append-only Events → ContextSnapshot (SHA-256 hash)
  → Deterministic Ripple Planner (R1–R10) → Plan Diff + Why Trace
  → POST /api/tts (on-click, cached) [FastAPI → Bulbul v3 TTS]
```

---

## Status (2026-12-25)

- **Done (Days 1–4 complete, tagged `day1-demo` → `day4-demo`):**
  - Full-stack modular monolith (FastAPI + 12-table SQLite WAL + React/TS/Vite/Tailwind Obsidian + Volt PWA + multi-stage `Dockerfile`)
  - **55 South Indian/hostel foods** (`IFCT_2017_USDA_cooked_est`) + **28 curated exercises** with home swaps & pain `risk_tags`
  - **Live deterministic Ripple Engine (`R1`–`R10`)** + **Plan Diff & Why** + live **Nutrition**, **Train**, and **Progress** tabs
  - **All 4 Sarvam integrations wired server-side:** `saaras:v4` STT, `sarvam-105b-conversations`, `bulbul:v3` TTS (SHA-256 SQLite cached), lazy cached `/transliterate` fallback
  - **Automated tests:** `18/18 pytest` passing; `tsc -b && vite build` clean
- **Live 15-Utterance Tanglish Evaluation (`scripts/eval_tanglish.py`, 2026-12-25):**
  - Strict Pydantic v2 pass rate: **15/15 (100.0%)**
  - Field-level extraction accuracy (time/budget/gym/sleep/pain/clarification): **10/10 (100.0%)**
  - Deterministic food resolution rate: **13/14 (92.9%)**
  - Latency: **p50 594.1 ms** · **p95 1,073.5 ms**
- **Remaining (Day 5):** Real phone mic check (`.webm`/`.mp4`), TTS ear-check, HTTPS deploy, 3-minute demo video, and submission before Dec 30.

---

## Quickstart (Live Verification Scripts)

```powershell
# 1. Copy .env.example to .env and paste your SARVAM_API_KEY (never commit .env)
Copy-Item .env.example .env

# 2. Run Sarvam live smoke tests (requires httpx & pydantic)
$env:PYTHONIOENCODING="utf-8"
python scripts/sarvam_smoke_test.py
python scripts/sarvam_ab_test.py
```

*Full backend/frontend setup commands are documented in [WORKFLOW.md](WORKFLOW.md).*

---

## Documentation Index

| Document | Purpose |
| :--- | :--- |
| [PRD.md](PRD.md) | Product requirements, user stories, demo script, NFRs |
| [TRD.md](TRD.md) | Tech stack, 12-table SQLite schema, REST API contract, verified Sarvam specs |
| [SPECS.md](SPECS.md) | Exact rules (`R1`–`R10`), `food_resolver`, NULL-safe math, `S(e)`, JSON contracts |
| [DESIGN.md](DESIGN.md) | Living Plan wireframe, tokens, component states, accessibility |
| [WORKFLOW.md](WORKFLOW.md) | Local dev, git/streak rules, testing, deployment & demo runbook |
| [RIPPLE_PRODUCT_BASELINE.md](RIPPLE_PRODUCT_BASELINE.md) | Locked product decisions & differentiators (D1–D5) |
| [RIPPLE_ARCHITECTURE.md](RIPPLE_ARCHITECTURE.md) | High-level modular monolith architecture |
| [RIPPLE_HACKATHON_EXECUTION_PLAN.md](RIPPLE_HACKATHON_EXECUTION_PLAN.md) | Solo 5-day roadmap & exit gates |
| [RIPPLE_SCOPE_AND_RISKS.md](RIPPLE_SCOPE_AND_RISKS.md) | P0/P1/P2 scope, risks, open decisions, independent review |
| [SARVAM_SPIKE_REPORT.md](SARVAM_SPIKE_REPORT.md) | Official-doc due diligence + live test log |

---

## Privacy, Safety & Limitations

- Voice/text is sent server-side to Sarvam AI (India data residency) only after explicit user consent.
- Demo user **Arun** uses clearly badged synthetic 7-day history.
- Food prices are approximate and user-editable.
- RIPPLE never diagnoses nutrient deficiencies, prescribes supplements, or gives injury-rehab instructions.
