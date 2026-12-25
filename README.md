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

- **Done:** Product baseline, architecture, PRD/TRD/SPECS/DESIGN/WORKFLOW, git repo + secret-safe `.gitignore`, and **live Sarvam API verification** (`scripts/sarvam_smoke_test.py`, `scripts/sarvam_ab_test.py`):
  - LLM (`sarvam-105b-conversations`, `json_object` + 2-shot): **10/10 valid JSON, 10/10 Pydantic pass, p50 324.5 ms**
  - STT (`saaras:v4`, `mode="codemix"`): exact Tanglish WAV round-trip (`2,651.6 ms`, `language_probability=1.0`)
  - TTS (`bulbul:v3`, `ratan`/`ishita`): `HTTP 200` (`1.3–2.4 s`)
  - Transliterate: `HTTP 200` (`589–831 ms`; phonetic output confirmed — RapidFuzz stays primary)
- **Next:** Day 1 scaffolding (`backend/`, `frontend/`, 12-table SQLite schema, first deployed vertical slice).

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
