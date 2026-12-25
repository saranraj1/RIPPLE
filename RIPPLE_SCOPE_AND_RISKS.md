# RIPPLE — Scope, Risks & Independent Review

- **Document:** `RIPPLE_SCOPE_AND_RISKS.md`
- **Version:** `1.0.0`
- **Last Updated:** `2026-12-23`
- **Status:** `LOCKED BASELINE` (independent recommendations flagged for owner review)
- **Companion Docs:** [RIPPLE_PRODUCT_BASELINE.md](RIPPLE_PRODUCT_BASELINE.md) · [RIPPLE_ARCHITECTURE.md](RIPPLE_ARCHITECTURE.md) · [RIPPLE_HACKATHON_EXECUTION_PLAN.md](RIPPLE_HACKATHON_EXECUTION_PLAN.md)

---

## 1. Implementation Scope Register

### P0 — Must Build (Critical Path)
- Modular monolith: FastAPI + React/TS/Vite/Tailwind + SQLite (slim 12-table schema).
- Consent gate, `DELETE /api/me`, synthetic Arun 7-day history banner.
- Append-only `events` + deterministic `ContextSnapshot` + `snapshot_hash`.
- Sarvam Gateway (server-side only): **Saaras v4** STT (`mode="codemix"`), **Sarvam 105B Conversations** structured JSON extraction (`json_schema`), **Bulbul v3** TTS (on-click + SHA-256 cache), cached **Transliterate** fallback (non-blocking).
- Closed Pydantic validation + Confirmation Card + manual/text fallback.
- Initial **50–60 verified South Indian/hostel foods** (nullable 12-nutrient schema, Tamil aliases, approx editable prices).
- Initial **25–30 verified exercises** (compound-first, direct/indirect ratio, equipment, risk tags, home swaps, basic supersets).
- Deterministic Ripple Engine (`R1`–`R10` with explicit precedence) + experimental `S(e)` heuristic.
- **Living Plan** home screen + real **Plan Diff + Why Panel**.
- `pytest` determinism/nutrition/safety tests + 15–20 real Tanglish utterance eval.
- Single HTTPS deployment + recorded 3-min demo video.

### P1 — Build Only If P0 Is Green & Deployed
- Expand food DB from 50–60 → **80–100 verified foods**.
- Expand exercise library from 25–30 → **40–50 exercises**.
- Standing constraint promotion proposal (*"You used 30 min 4 times — make default?"*).
- Enhanced Progress charts & weekly summary polish.
- Optional `ffmpeg` remux-to-WAV helper (promote to P0 *only* if Day 1 live browser `.webm`/`.mp4` test fails).

### P2 — Deferred (Post-Hackathon)
- Full `Feature addition.md` v2 tables (`exercise_evidence`, `training_methods`, `exercise_method_compatibility`), biomechanics (ROM, resistance profile, muscle-length emphasis).
- Advanced training methods: BFR, myo-reps, cluster sets, complex eccentric protocols, lengthened partials.
- `Sarvam Vision` / `Sarvam Extract` food-label photo scanning.
- Native mobile app, pose estimation, wearables, ML recommender, social features, calendar sync.

### Explicit Exclusions (Do Not Build)
- Microservices, queues, vector DBs, `EmbeddingGemma 2`, `Sarvam Prism`, `/text-lid`, Samvaad Voice Agents, streaming STT.
- OpenAPI TS codegen, GitHub Actions CI bloat, full recipe builder, clinical deficiency diagnosis, rehab/injury treatment advice.
- Unconstrained LLM plan mutation or hardcoded demo diffs.

---

## 2. Risk Register

| ID | Risk | Likelihood | Impact | Mitigation / Fallback |
| :--- | :--- | :--- | :--- | :--- |
| **RK-1** | **Sarvam live API mismatch** (exact TTS field `language_code` vs `target_language_code`, `keyterms` multipart encoding, `json_schema` strictness, browser `.webm`/`.mp4` rejection) | High | High | Run Pre-Day 1 smoke test before coding; keep optional `ffmpeg` fallback + `json_object` prompt fallback. |
| **RK-2** | **Solo data-entry crunch** (hand-verifying 80–100 foods + 40–50 exercises eats 2+ days) | High | High | Stage strictly: ship 50–60 foods + 25–30 exercises first; expand only after Day 3 exit gate. |
| **RK-3** | **LLM confuses pain vs. soreness or invents quantities** | Medium | High | Explicit prompt rule (ambiguous → `pain`), Pydantic `extra="forbid"`, Confirmation Card always required, manual override. |
| **RK-4** | **Credit exhaustion (`402`) / rate limit (`429`) during judging** | Medium | High | SHA-256 TTS cache; on-click TTS only; circuit-break `402`; 1 jittered retry on `429`; clickable sample text chips. |
| **RK-5** | **Free-host 10–30 s request timeouts** | Medium | Medium | Separate `/transcribe`, `/interpret`, `/confirm`, `/tts`; explicit `httpx` timeouts (15s / 12s / 10s / 5s). |
| **RK-6** | **IFCT 2017 / NIN licensing ambiguity for public GitHub repo** | Low–Med | Medium | Document source attribution & version per row; verify redistribution terms before committing bulk scraped tables. |
| **RK-7** | **Rule conflicts in `R1`–`R10` (e.g., `R2` vs `R10`, `R1` vs `R8`)** | Low | Medium | Lock explicit 4-stage execution order in [RIPPLE_ARCHITECTURE.md](RIPPLE_ARCHITECTURE.md) and write unit tests per conflict pair. |
| **RK-8** | **Not yet a git repo** (breaks Hackathon daily commit streak + backup safety) | Low *(Resolved)* | Medium | **Resolved 2026-12-24:** `git init` + `.gitignore` protecting `.env`, `.reentry/`, `*.db` completed. Keep committing daily on public GitHub. |

---

## 3. Open Decisions Register (Needs Owner Sign-Off / Live Evidence)

| ID | Open Question | Owner / Unblock | Status |
| :--- | :--- | :--- | :--- |
| **OQ-1** | Extra hackathon API credits or special tier beyond ₹100 signup quota? | Check Sarvam Discord / email | OPEN |
| **OQ-2** | Exact Pay-as-you-go RPM/TPM limits for LLM & TTS on owner's account? | Sarvam Dashboard → Rate Limits | OPEN |
| **OQ-3** | Is Zero Data Retention selectable on Pay-as-you-go workspace? | Sarvam Dashboard → Workspace Data Policy | OPEN |
| **OQ-4** | Single HTTPS hosting target (e.g., Render vs. Railway vs. Fly.io)? | Owner choice Day 1 | OPEN |
| **OQ-5** | Do `saaras:v4` + `sarvam-105b-conversations` + `bulbul:v3` each count as separate products toward the 30-pt leaderboard cap? | Confirm on Discord | OPEN |
| **OQ-6** | Should `bulbul:v3` be gated behind Day 3 stability or built Day 1? *(See Recommendation #3 below.)* | Owner sign-off | OPEN |

---

## 4. AGENT'S INDEPENDENT PRODUCT & ENGINEERING RECOMMENDATIONS

> Candid review from Principal Product Architect / Staff Engineer / Critical Reviewer perspective. **None of these silently override locked decisions**; items marked *Proposes baseline change* require owner approval.

### 1. Is the 80–100 food target realistic for a solo five-day build?
- **Issue:** Hand-verifying 80–100 foods × 12 nutrients × Tamil aliases × prices takes 1.5–2 full days alone.
- **Evidence / Reasoning:** A solo developer also owns FastAPI, React UI, Sarvam integration, deterministic planner, tests, deployment, and demo video.
- **Severity:** **High**
- **Recommended Action:** Keep 80–100 as the **expansion target**, strictly gate MVP at **50–55 verified core foods** (South Indian tiffin + hostel staples covering Arun's demo & common queries), and only expand on Day 4 afternoon if P0 is frozen.
- **Baseline Impact:** Implementation recommendation (matches staged baseline).

### 2. Is 25–30 initial exercises enough to demonstrate meaningful training intelligence?
- **Issue:** Determining whether 25–30 exercises covers push/pull/hinge/squat/core + gym/home swaps + pain exclusions.
- **Evidence / Reasoning:** 6 movement patterns × 2 gym options + 2 home/dumbbell options + 1 pain-safe alt = **24–30 exercises**. That's genuinely enough for clean substitutions, compound-first selection, and antagonist supersets without dead rows.
- **Severity:** **Low**
- **Recommended Action:** Ship **28 crisp, fully tagged exercises** (every single one having a valid home/dumbbell substitute and risk tags) instead of rushing 50 half-tagged entries.
- **Baseline Impact:** Implementation recommendation (matches locked balanced scope).

### 3. Is Bulbul v3 worth making a primary integration, or optional until the core loop works?
- **Issue:** Putting TTS inside the Day 1–2 critical path risks distracting from the core Voice → Diff loop.
- **Evidence / Reasoning:** Live tests on 2026-12-24 confirmed `bulbul:v3` (`ratan`/`ishita`) returns `HTTP 200` (1.3–2.4 s) for both `language_code` and `target_language_code`; only human ear-check of `₹62`/`28 min` pronunciation remains. TTS *does* unlock the 3rd unique Sarvam product for the 30-pt leaderboard cap and makes a strong demo finish.
- **Severity:** **Medium**
- **Recommended Action:** **Keep Bulbul v3 locked in the submission**, but **build it on Day 4** (after STT + LLM + Planner + Diff are green on Day 3), with a cached audio clip and non-blocking text-only fallback.
- **Baseline Impact:** Implementation sequencing recommendation (preserves locked integration).

### 4. Is Transliterate actually necessary if deterministic aliases and fuzzy matching are well designed?
- **Issue:** Extra network call (latency + failure surface) inside `food_resolver.py` for a 50–100 food DB.
- **Evidence / Reasoning:** For 50–100 South Indian foods, a curated table of Tamil script + romanized variants (`idli`, `idly`, `இட்லி`, `dosa`, `dosai`, `தோசை`) plus RapidFuzz handles ~95% of inputs in <2 ms offline. Transliterate only helps on *unanticipated* Tamil spelling variants.
- **Severity:** **Low–Medium**
- **Recommended Action:** Wire `transliterate.py` strictly as a **lazy, SQLite-cached fallback** triggered *only* when exact alias + RapidFuzz (`score < 85`) both miss. Never let it block meal logging if it times out.
- **Baseline Impact:** Implementation recommendation (matches locked fallback role).

### 5. Is the combined Recovery + Constraint demo too complicated for a short judging session?
- **Issue:** Packing sleep + soreness + time crunch + gym closure + budget cut + B12 honesty + Tamil TTS into 3 minutes risks rushing the hero moment.
- **Evidence / Reasoning:** Judges remember **one clean cause → effect chain**. The strongest 3-part input is **1) poor sleep (5 hrs), 2) 30 min time, 3) ₹70 dinner budget** — keep gym closure as an optional 10-second click *after* the main Ripple, not crammed into the opening sentence.
- **Severity:** **Medium**
- **Recommended Action:** Tighten the primary spoken sentence to those 3 crisp signals so the cross-domain Ripple (`R2` + `R1` + `R4`) lands immediately in the Diff panel; show gym toggle only as a bonus stress-test click.
- **Baseline Impact:** Implementation / demo scripting recommendation (preserves locked demo concept).

### 6. Is the `ContextSnapshot` design sufficiently minimal?
- **Issue:** Nested Pydantic models with full per-field provenance wrappers can slow down serialization and diffing.
- **Evidence / Reasoning:** For a solo 5-day build, you only need provenance on the **top-level effective fields** that actually drive rules (`time_min`, `budget_inr`, `gym_ok`, `sleep_hours`, `pain_flags`, `nutrition_coverage`).
- **Severity:** **Low**
- **Recommended Action:** Keep `provenance: dict[str, Provenance]` flat at the rule-input level (not wrapping every scalar inside nested objects). Exclude `as_of` wall-clock seconds when hashing `snapshot_hash` so determinism tests stay clean.
- **Baseline Impact:** Implementation recommendation.

### 7. Are the ten planning rules (`R1`–`R10`) logically compatible?
- **Issue:** Two genuine conflicts existed in the un-ordered list:
  1. **`R2` vs `R10`:** `R2` triggers on *"poor readiness + repeated low recorded energy"*, while `R10` forbids claiming low energy on incomplete logs.
  2. **`R1` vs `R8`/`R2`:** Compressing workout time (`R1`) must happen *after* pain exclusions (`R8`) and readiness volume caps (`R2`), not before.
  3. **`R5` vs `R6`:** Meal timing relative to workout vs. rest day are mutually exclusive.
- **Severity:** **High**
- **Recommended Action:** Enforce the **4-stage deterministic pipeline** documented in [RIPPLE_ARCHITECTURE.md](RIPPLE_ARCHITECTURE.md) Section 6 (`Safety/Data Gate → Readiness/Equipment/Schedule → Time Fit → Nutrition`), and write a `pytest` test for each conflict pair.
- **Baseline Impact:** Implementation recommendation (makes locked rules unambiguous).

### 8. Is the proposed exercise score `S(e)` defensible?
- **Issue:** Multiplying 4 subjective 0–1 / 1–5 ratings divided by `[T + λF]` is sensitive to arbitrary scaling and has zero clinical validation.
- **Evidence / Reasoning:** A judge with an ML/math background will immediately ask *"where did λ=1.5 come from?"*
- **Severity:** **Medium**
- **Recommended Action:** Keep `S(e)` as an **explicitly labeled experimental heuristic** (not a validated model), document the exact constant table in `planner/rules.py`, and never cite it as "scientific proof" in the pitch. Explain *why* a candidate won using plain human tags (`compound`, `12 min`, `low fatigue`, `no shoulder stress`) rather than raw `S(e)` decimals.
- **Baseline Impact:** Implementation recommendation.

### 9. What is the most likely technical failure?
- **Issue:** **Sarvam STT / LLM live mismatch or browser `MediaRecorder` codec rejection** (especially iOS Safari fragmented `audio/mp4` or Tanglish numeral parsing `"moonu"` → `null`).
- **Evidence / Reasoning:** Core API smoke tests passed on 2026-12-24 (STT WAV 200, LLM 10/10 with `json_object` + 2-shot, TTS 200, Transliterate 200), but real Chrome `.webm` and iOS Safari `.mp4` `MediaRecorder` uploads have **not** yet been tested live. In hackathons, unverified browser-audio assumptions kill more demos than architecture bugs.
- **Severity:** **Critical**
- **Recommended Action:** **Do not write frontend/backend feature code until the 2-hour Pre-Day 1 live smoke test passes.** Always keep clickable sample Tanglish text chips visible on the Living Plan as a 1-click fallback.
- **Baseline Impact:** Implementation sequencing recommendation (critical gate).

### 10. What can be removed without weakening differentiation?
- **Issue:** Extra schema tables (`meals`, `meal_items`, `set_logs`, `workout_sessions`, `nutrients`, `reference_values`, `food_portions`, `food_prices`) add ORM boilerplate without changing the user experience.
- **Severity:** **Medium**
- **Recommended Action:** Fold `meal_items` and `set_logs` into validated JSON payloads inside append-only `events`; store `reference_values` as a Python constant dict in `nutrition/assessment.py`; store `approx_price_inr` directly on `foods`. Cuts DB surface from ~21 tables → **12 tables** with zero loss to D1–D5.
- **Baseline Impact:** Implementation recommendation.

### 11. What should be built earlier than the current plan suggests?
- **Issue:** In `Plan.md`, the **Plan Diff + Why Panel** is scheduled on Day 4 — dangerously late for the **hero feature (D3)**.
- **Severity:** **High**
- **Recommended Action:** Render a **bare-bones JSON/card Diff + Why trace by Day 1/3** (even before styling!) so you validate the exact contract and story 24 hours earlier. Style it on Day 4.
- **Baseline Impact:** Implementation sequencing recommendation.

### 12. What is missing from privacy, safety, testing, and deployment strategy?
- **Issue:** Four concrete gaps remain:
  1. **No `.git` repo yet** — risking data loss and zero Hackathon Build Streak points.
  2. **No automated extraction regression test** locked in `pytest` (using recorded fixtures once live calls succeed).
  3. **No explicit `402` circuit-breaker** design (a depleted ₹100 credit balance would silently break the app mid-judging).
  4. **No explicit non-English TTS fallback text** (if `bulbul:v3` misreads `₹62` or `3×10`, deterministic text formatter should emit `"62 rupees"` and `"3 sets of 10 reps"` for TTS input).
- **Severity:** **High**
- **Recommended Action:** Add `.gitignore` + `git init` immediately; build a `tts_text_normalizer()` helper; add explicit `402`/`429` circuit-breaker tests; keep a recorded 3-min backup demo video ready before submission.
- **Baseline Impact:** Implementation recommendation.
