> **Superseded Notice (2026-12-25):** For the full day-by-day build plan with **working daily demos** and strict pass/fail gates, use [RIPPLE_5DAY_MASTER_PLAN.md](RIPPLE_5DAY_MASTER_PLAN.md). This document is retained as the compact summary baseline.

# RIPPLE — Solo Hackathon Execution Plan

- **Document:** `RIPPLE_HACKATHON_EXECUTION_PLAN.md`
- **Version:** `1.0.0`
- **Last Updated:** `2026-12-23`
- **Status:** `LOCKED BASELINE`
- **Team:** 1 experienced developer, full-time (5-day sprint: Dec 25 – Dec 30, 2026)
- **Companion Docs:** [RIPPLE_PRODUCT_BASELINE.md](RIPPLE_PRODUCT_BASELINE.md) · [RIPPLE_ARCHITECTURE.md](RIPPLE_ARCHITECTURE.md) · [RIPPLE_SCOPE_AND_RISKS.md](RIPPLE_SCOPE_AND_RISKS.md)

---

## 1. Execution Strategy: Vertical Slice First

Never build isolated backend layers for 3 days and integrate on Day 4. Every day ends with a **working, deployed, testable end-to-end slice**.

**Slice 0 (Day 1 target):**
`Voice/Text input → Saaras STT → 105B JSON proposal → Pydantic validation → Confirmation Card → Event commit → ContextSnapshot rebuild → Dummy replan → Visible Diff + HTTPS URL`

---

## 2. Five-Day Roadmap (Solo Developer Baseline)

| Day | Focus & Deliverables | Dependencies | Exit Gate (Must Pass Before Moving On) | Fallback Scope (If Behind by >3 hrs) |
| :--- | :--- | :--- | :--- | :--- |
| **Pre-Day 1 (2h)** | `git init` + `.gitignore` (protect `.env`/keys); set `SARVAM_API_KEY`; run live Sarvam smoke test (STT `.webm`/`.mp4`/`.wav`, LLM 10 utterances, TTS Tamil voice + `₹62`). | Sarvam API key & sample audio clips | Exact field names, codecs, Tamil speaker ID, and error shapes confirmed (no `# UNVERIFIED` blockers left). | If TTS voice/pronunciation misbehaves, pin `bulbul:v3` `ratan` with spoken-friendly text (`"62 rupees"`). |
| **Day 1** | FastAPI + React/Vite/Tailwind + SQLite scaffold; slim 12-table schema; `events` + `ContextSnapshot` v0; `sarvam/stt.py` + `sarvam/llm.py`; Pydantic extraction + Confirmation Card; consent gate; deploy to single HTTPS host. | Pre-Day 1 smoke test | Real HTTPS URL live; user speaks Tanglish (or types), sees transcript + proposal, confirms, event saves to SQLite. | Deploy backend + static frontend separately if single-container setup stalls >1 hr. |
| **Day 2** | Seed **50–60 verified Indian/hostel foods** (macros + 12-nutrient nullable schema + Tamil aliases + approx prices); `food_resolver.py` (with RapidFuzz + cached Transliterate fallback); meal logging; `calculator.py` (NULL-safe + coverage %); `assessment.py` (7-day completeness); Nutrition screen + unit tests. | Day 1 DB & API | Logging `"moonu idli sambar"` resolves accurately or asks confirmation; Nutrition screen shows lower-bound totals, coverage %, incomplete day banner, B12/Vit D `"Not assessable"`. | Hold at **50 foods** and defer 80–100 expansion until Day 4 is green. |
| **Day 3** | Seed **25–30 verified exercises** (compound-first, direct/indirect ratio, equipment, risk tags, home swaps); `readiness.py` + `safety.py`; `planner/rules.py` (`R1`–`R10` with precedence); `planner/ripple.py` (deterministic + `S(e)` heuristic + `Diff` + `Trace`); synthetic Arun 7-day seed; `pytest` determinism + safety suite. | Day 2 nutrition signals | Single update (5 hrs sleep + 30 min + ₹70) deterministically mutates **both** workout and dinner; identical snapshot produces identical hash/plan; pain flag excludes aggravating exercises. | Drop `S(e)` tuning polish; use simple compound-first priority scoring with working `R1`–`R10`. |
| **Day 4** | **Living Plan** home screen; hero **Plan Diff + Why Panel**; full voice→diff flow; **Bulbul v3 TTS** (on-click + SHA-256 cache); Secondary Train (simple set log + timer) & Progress views; Settings (consent + delete data); mobile browser test (Android/iOS); **15–20 Tanglish utterance eval script**. | Day 3 planner & Day 2 food DB | Stranger can run full Recovery + Constraint Ripple demo from phone/laptop with zero manual DB edits; real eval table generated. | If TTS unstable on a browser, keep working cached WAV + text fallback. Skip food expansion beyond 60 if behind. |
| **Day 5** | **Feature freeze 12:00 PM.** Full verification (`pytest`, safety tests, user isolation/delete, mic test, manual fallback); architecture diagram; README (setup + limitations + honest eval metrics); record 3-min demo video; submit with buffer before Dec 30 deadline. | Day 4 green build | All acceptance criteria verified; live URL + backup demo video + public GitHub repo ready. | Never add new features after Day 5 noon. Fix blockers only. |

**Hackathon Leaderboard Hygiene (Daily, 5 min):**
- Commit to public GitHub repo every sprint day (5 days = 15/15 Build Streak pts).
- Ensure code visibly calls 3 unique Sarvam products (`saaras:v4`, `sarvam-105b-conversations`, `bulbul:v3`) = 30/30 Build with Sarvam pts.
- Submit progress updates and 2 tagged social posts (`@SarvamAI`, `@SarvamForDevs`) via official forms.

---

## 3. Tanglish Extraction Evaluation Plan (Day 4)

Run **15–20 real Tamil, English, and Tanglish utterances** (including the 10 benchmark utterances from [SARVAM_SPIKE_REPORT.md](SARVAM_SPIKE_REPORT.md)) through the live extraction endpoint and record **actual observed results** (never fabricate metrics):

| Metric | Definition | Target (Engineering Goal, Not Claimed) |
| :--- | :--- | :--- |
| Valid JSON / Pydantic Pass Rate | % passing strict `extra="forbid"` schema on first try (and after 1 repair) | ≥90% first-try / ≥95% with 1 repair |
| Field-Level Extraction Accuracy | % matching expected intents, constraints, sleep, pain vs. soreness | Measure & report verbatim |
| Food Resolution Accuracy | % mapping spoken food names (`idli`, `இட்லி`, `moonu idli`) to correct DB item or ambiguity prompt | Measure & report verbatim |
| p50 / p95 Latency | Measured server-side for STT, LLM, and TTS separately | Report real ms |
| Fallback Behavior | Verify `402`/`429`/timeout/bad-JSON cleanly degrades to editable manual input | 100% pass (zero silent state corruption) |

---

## 4. Acceptance Criteria Checklist

- [ ] **Context & Determinism:** Same `ContextSnapshot` + `rules_version` yields identical `plan_json` and `snapshot_hash`.
- [ ] **Cross-Domain Ripple:** One Recovery + Constraint update changes **both** workout and dinner recommendation in the live planner with inspectable `R1`/`R2`/`R4` trace.
- [ ] **Nutrition Honesty:** Hand-calculated macros match; `NULL` stays `NULL`; coverage % displayed; incomplete days ≠ zero; B12 & Vit D marked non-assessable.
- [ ] **Exercise Safety:** Pain flags (`R8`) exclude aggravating `risk_tags`; workout time ≤ `available_time_min`; equipment constraints respected; missed workouts add zero compensatory volume.
- [ ] **Sarvam Safety:** Unconfirmed proposals never mutate state; API key never reaches frontend; consent recorded before calling Sarvam; manual fallback works when Sarvam is offline.
- [ ] **Privacy:** `DELETE /api/me` cascades cleanly; synthetic persona Arun clearly badged `"Synthetic 7-day history"`.

---

## 5. Single Highest-Value Next Engineering Task

**Task:** **Pre-Day 1 Sarvam Live Verification & Repo Bootstrap** (2 hours)

**Exact Acceptance Criteria:**
1. Initialize git repository in `c:\project\RIPPLE` with `.gitignore` excluding `.env`, `.reentry/`, `__pycache__/`, `node_modules/`, `*.db`. (Never commit `SARVAM_API_KEY`.)
2. Run one standalone Python script (`scripts/sarvam_smoke_test.py` using `httpx`) against live `SARVAM_API_KEY` verifying:
   - `POST /speech-to-text` (`saaras:v4`, `mode="codemix"`) on at least 1 Tamil/Tanglish `.webm` or `.wav` clip + 1 `.mp4`/`.m4a` clip if available (record status, latency, JSON keys, `keyterms` encoding).
   - `POST /v2/chat/completions` (`sarvam-105b-conversations`, `response_format={"type":"json_object"}` + schema + 2-shot) on the 10 utterances from [SARVAM_SPIKE_REPORT.md](SARVAM_SPIKE_REPORT.md) (**DONE 2026-12-24:** 10/10 valid JSON, 10/10 Pydantic pass, p50 324.5 ms).
   - `POST /text-to-speech` (`bulbul:v3`, `ratan`/`ishita`) on `"₹62 dinner budget, 28 minutes workout"` in Tamil/Tanglish (record exact field name `language_code` vs `target_language_code`, audio size, latency, audible pronunciation).
   - `POST /transliterate` on `"இட்லி"`, `"தோசை"`, `"சாம்பார்"` (record latency and output).
3. **DONE (2026-12-24):** Updated live-verified results in [SARVAM_SPIKE_REPORT.md](SARVAM_SPIKE_REPORT.md) and [RIPPLE_ARCHITECTURE.md](RIPPLE_ARCHITECTURE.md). Remaining checks: browser `.webm`/`.mp4` mic uploads and human ear-check of TTS `.wav` files.
