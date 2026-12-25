# RIPPLE — Workspace Agent Rules (Locked Baseline)

Always follow these rules when working inside `c:\project\RIPPLE`:

1. **Architecture Guardrail:** Keep RIPPLE a **solo modular monolith**: FastAPI + Pydantic v2 + SQLite (12-table MVP schema in `TRD.md`) + React/TS/Vite/Tailwind. Do NOT add microservices, queues, vector DBs, streaming STT, or OpenAPI TS codegen.
2. **LLM Never Mutates State Directly:** Sarvam AI only transcribes (`saaras:v4`), proposes structured JSON (`sarvam-105b-conversations`), triages safety/routing signals (`sarvam-prism` via `POST /v2/systemone` with deterministic fallback), speaks deterministic explanations (`bulbul:v3`), or assists fallback transliteration (`/transliterate`). All nutrition math, exercise selection, safety rules (`R8`), and plan diffs run in deterministic Python. Every state-changing proposal requires Pydantic v2 validation (`extra="forbid"`) + user confirmation.
3. **Live-Verified Sarvam Contracts (2026-12-24):**
   - `POST /speech-to-text`: `model="saaras:v4"`, `mode="codemix"`, **`keyterms` MUST be `json.dumps([...])`** (repeated keys return `400`). Max 30 s.
   - `POST /v2/chat/completions`: `model="sarvam-105b-conversations"`, `temperature=0.0`, **`response_format={"type": "json_object"}` + schema + 2 Tanglish few-shots** (avoid `json_schema strict=False`, which stalled 3/10 live).
   - `POST /text-to-speech`: `model="bulbul:v3"`, `speaker="ratan"` or `"ishita"`, `language_code="ta-IN"`, SHA-256 cached, on-click only.
   - `POST /transliterate`: Lazy cached fallback only; output is phonetic (`Itali`, `Champaar`), so always route through RapidFuzz.
   - `POST /v2/systemone`: `model="sarvam-prism"`, advisory safety/routing triage only (`noul`/`choice`/`score` schema with finite numeric guards and `deterministic_triage_fallback`). Never mutates state directly.
4. **Secret Hygiene:** `SARVAM_API_KEY` lives strictly in `.env` (server-side only). NEVER print, log, hardcode, or commit it.
5. **Epistemic Honesty:** `NULL != 0`. Never invent nutrient values, clinical diagnoses, or fake eval accuracy. Label `S(e)` as an experimental heuristic. Label Arun's 7-day history as synthetic.
6. **Verify Before Done:** Run `pytest` and real end-to-end checks before claiming a slice is complete.
7. **Git Boundary:** Create local feature branches and commits freely; NEVER push to remote unless explicitly instructed.
