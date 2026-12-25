# RIPPLE — Developer & Demo Workflow

- **Version:** `1.0.0`
- **Last Updated:** `2026-12-25`
- **Status:** `READY FOR PROTOTYPE`
- **Related Docs:** [PRD.md](PRD.md) · [TRD.md](TRD.md) · [SPECS.md](SPECS.md) · [DESIGN.md](DESIGN.md) · [RIPPLE_HACKATHON_EXECUTION_PLAN.md](RIPPLE_HACKATHON_EXECUTION_PLAN.md)

---

## 1. Local Development Setup (Windows PowerShell)

### Prerequisites
- Python `3.11+` (`3.11.5` verified) + `uv` (`0.9.26` verified)
- Node.js `20+` + `npm`
- Git
- `.env` populated with `SARVAM_API_KEY` (already created, gitignored)

### Backend Setup (once `backend/` is scaffolded)
```powershell
cd C:\project\RIPPLE\backend
uv venv
uv pip install fastapi "uvicorn[standard]" pydantic httpx sqlalchemy rapidfuzz pytest pytest-asyncio python-multipart
.\.venv\Scripts\python.exe -m app.db.seed      # reset & seed Arun + foods + exercises
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### Frontend Setup (once `frontend/` is scaffolded)
```powershell
cd C:\project\RIPPLE\frontend
npm install
npm run dev      # http://localhost:5173 (proxies /api -> http://127.0.0.1:8000)
```

### Quick Health & Live Verification
```powershell
cd C:\project\RIPPLE
# Live Sarvam verification scripts (never print/commit SARVAM_API_KEY)
$env:PYTHONIOENCODING="utf-8"
python scripts/sarvam_smoke_test.py
python scripts/sarvam_ab_test.py
```

---

## 2. Git & Hackathon Leaderboard Workflow

Sarvam Year-End Hackathon scoring (Dec 25 – Dec 30, 2026):
- **Build Streak:** 3 pts/day × 5 days = **15 pts** (commit daily to public GitHub repo).
- **Build with Sarvam:** 10 pts × unique Sarvam product (cap 3) = **30 pts** (`saaras:v4`, `sarvam-105b-conversations`, `bulbul:v3`).
- **Progress:** Started (5) → Building (15) → Shipped (25) with public README + working URL/video.
- **Share:** 10 pts × 2 tagged posts (`@SarvamAI`, `@SarvamForDevs`).

### Branching & Commit Rules (Solo Dev)
- Keep `main` always runnable/deployed.
- Use short local feature branches (`feat/day1-vertical-slice`, `feat/day2-nutrition`, `feat/day3-ripple`, `feat/day4-ui-tts`).
- Commit atomically at every green slice:
  - Example: `git commit -m "feat(day1): scaffold fastapi, sqlite 12-table schema, and sarvam gateway"`
- **Secret check before every commit:**
  ```powershell
  git status --short
  git diff --cached | Select-String -Pattern "SARVAM_API_KEY=|sk-"
  ```
- **Never push to remote unless explicitly requested/ready.**

---

## 3. Daily Vertical-Slice Build Loop

1. **Morning (15 min):** Confirm today's exit gate from [RIPPLE_HACKATHON_EXECUTION_PLAN.md](RIPPLE_HACKATHON_EXECUTION_PLAN.md). Read `.agent/memory/CURRENT_STATUS.md`.
2. **Build slice (backend → tests → UI):** Keep changes minimal; avoid speculative abstractions.
3. **Verify empirically:**
   - Run `pytest` on `backend/tests/`.
   - Exercise real browser flow (mic or text chip → confirm → diff → TTS).
   - Check `/api/health` and server logs (confirm zero API key leaks).
4. **Snapshot & update status:** Commit locally, update `.agent/memory/CURRENT_STATUS.md` with exact passing/pending state.

---

## 4. Test & Evaluation Workflow

- **Unit & Determinism Suite (`pytest`):**
  - `test_nutrition.py`: Hand-calculated macros, `NULL != 0`, coverage %, B12/Vit D non-assessable, incomplete days ≠ zero.
  - `test_exercise_safety.py`: `R8` pain exclusion, `R3` home substitution, `R1` duration `<= available_time_min`, `R9` no compensatory volume.
  - `test_ripple_determinism.py`: Identical `ContextSnapshot` yields byte-identical `plan_json` and `snapshot_hash`; conflict ordering (`R10` gates `R2`/`R7`; `R8`/`R2`/`R3` precede `R1`).
  - `test_food_resolver.py`: Exact Tamil alias, compound split (`"rice dal curd"`), RapidFuzz phonetic match (`"Itali"` → `idli`, `"Champaar"` → `sambar`), ambiguous top-3 prompt.
- **Day 4 Tanglish Eval (`scripts/eval_tanglish.py`):**
  - Run 15–20 real Tamil, English, and Tanglish utterances against live `/api/interpret`.
  - Log actual valid-JSON %, Pydantic pass %, field accuracy, food-resolution accuracy, and p50/p95 latency. Paste real numbers into `README.md`.

---

## 5. Production Deployment & Demo Runbook

1. **Build single origin:** `npm run build` inside `frontend/` → FastAPI serves `frontend/dist` at `/` and API at `/api/*`.
2. **Deploy HTTPS host:** Set `SARVAM_API_KEY`, `RIPPLE_ENV=production`, `DATABASE_URL=sqlite:///./ripple.db`. Verify `GET /api/health` returns `{"status":"ok","sarvam_mode":"live"}`.
3. **Real-device mic check:** Open HTTPS URL on Android Chrome (`.webm`) and iOS Safari (`.mp4`). If either container fails STT, flip `RIPPLE_ENABLE_FFMPEG=true` (and ensure `ffmpeg` is in the container image).
4. **Demo backup protocol:**
   - Pre-warm TTS cache by clicking **Listen (தமிழ்)** once before recording.
   - Keep clickable Tanglish sample chips visible in case venue Wi-Fi or mic fails.
   - Record a crisp **3-minute backup video** on Day 5 afternoon following [PRD.md](PRD.md) Section 5.
5. **Pre-submission check:** Public repo clean (no `.env`, no keys), README setup verified from scratch, submission form filed before **Dec 30**.
