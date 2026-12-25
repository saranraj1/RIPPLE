# Workflow: Day 1 Prototype Bootstrap

Execute sequentially when starting implementation:

1. **Create backend scaffold (`backend/`):**
   - `app/main.py` (`/api/health` + CORS + static mount fallback)
   - `app/core/config.py` (loads `.env` via `pydantic-settings` or `os.environ`)
   - `app/db/models.py` (12 tables exactly per `TRD.md` Section 3)
   - `app/db/session.py` (SQLite WAL mode + `get_db`)
   - `app/db/seed.py` (Arun synthetic profile + initial events)
2. **Implement Sarvam Gateway (`backend/app/sarvam/`):**
   - `client.py` (shared async `httpx`, timeouts `15s/12s/10s/5s`, `402` circuit breaker, 1 retry on `429`/`503`)
   - `stt.py` (`saaras:v4`, `mode="codemix"`, `keyterms=json.dumps([...])`)
   - `llm.py` (`sarvam-105b-conversations`, `json_object` + schema + 2-shot + `"one item per food"` fix)
   - `tts.py` (`bulbul:v3`, SHA-256 `tts_cache`, `tts_text_normalizer`)
   - `transliterate.py` (lazy cached fallback)
3. **Implement Vertical Slice 0:**
   - `POST /api/session/demo`, `POST /api/consent`, `POST /api/voice/transcribe`, `POST /api/interpret`, `POST /api/interpret/{id}/confirm`
   - Minimal `ContextSnapshot` v0 + `events` append
4. **Create frontend scaffold (`frontend/`):**
   - React + TypeScript + Vite + Tailwind + `Noto Sans Tamil`
   - `ConsentModal`, `MicBar` (with sample Tanglish chips), `ConfirmCard`, bare-bones `LivingPlan`
5. **Verify:**
   - `pytest` passes on schema + consent gate + LLM mock/live contract
   - End-to-end voice/text → transcript → confirm → event saved in SQLite
   - Local git commit on `feat/day1-vertical-slice` (never commit `.env`)
