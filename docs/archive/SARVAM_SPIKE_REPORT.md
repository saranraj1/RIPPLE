# SARVAM_SPIKE_REPORT.md

**Access Date:** 2026-12-23  
**Project:** RIPPLE (Sarvam AI Year-End Hackathon — Resolution Track 02: *Hit the Gym*)  
**Scope:** Technical due-diligence spike using **official Sarvam AI documentation** (`docs.sarvam.ai`, `sarvam.ai`). Unofficial sources are explicitly labeled.  
**Live Tests:** **VERIFIED LIVE (2026-12-24)** via `scripts/sarvam_smoke_test.py` and `scripts/sarvam_ab_test.py` (STT `.wav` round-trip & `.mp3` >30 s error, LLM 10-utterance A/B, TTS `bulbul:v3`, Transliterate). Browser `.webm`/`.mp4` real-mic uploads and human listening check of TTS `.wav` files still pending.

---

## 1. Summary Verdict

- **Viable for a 5-day build? YES.** Every API RIPPLE needs exists on Sarvam: `saaras:v4` (STT with `mode="codemix"` and `ta-IN`), `sarvam-105b-conversations` / `sarvam-105b` (OpenAI-compatible `/v2/chat/completions` with `response_format` `json_schema`/`json_object`), and `bulbul:v3` / `bulbul:v4-flash` (TTS with Tamil/English & code-mix support).
- **Biggest win:** `saaras:v4` natively accepts browser `audio/webm` (Opus) and `audio/mp4` / `x-m4a` (AAC) without mandatory `ffmpeg` transcoding (**verify on live clips**), and `mode="codemix"` directly targets Tanglish.
- **Biggest risk #1 (LLM reliability):** Exact Tanglish extraction accuracy (`"moonu idli"`, pain vs. soreness) and strictness of `json_schema` enforcement on `sarvam-105b-conversations` are **UNVERIFIED** without a live test.
- **Biggest risk #2 (TTS Tamil voices & currency):** `bulbul:v4-flash` has only ~3 Tamil personas and exact persona ID strings are **UNVERIFIED**; `bulbul:v3` has named speakers (`ratan`, `rohan`, `ishita`, `ritu`). Pronunciation of `₹62` and `28 minutes` in Tamil requires a live audition.
- **Biggest risk #3 (Privacy default vs. workspace toggle):** Official terms say Sarvam does not train on content without explicit opt-in consent, and workspaces have a retention policy toggle (down to 0 days). Verify your account's `Settings → Workspace → Data policy` before demoing with real voices.
- **Hackathon bonus:** The Year-End Hackathon leaderboard awards **up to 30 pts** for using up to **3 unique Sarvam products** (STT + LLM + TTS hits the cap) verified via your public GitHub repo, plus daily commit streak points (up to 15 pts for 5 days).
- **Action before coding:** Set `SARVAM_API_KEY`, run the live test script (Section 9) on Tamil/Tanglish audio + the 10 extraction utterances, and confirm exact `bulbul:v4-flash` Tamil speaker IDs and `language_code` vs. `target_language_code` on TTS.

---

## 2. Access and Hackathon Terms

| Item | Finding | Source URL (accessed 2026-12-23) | Status |
| :--- | :--- | :--- | :--- |
| API key generation | Generate manually from Sarvam Dashboard / Console (`indus.sarvam.ai` or `platform.sarvam.ai`). Displayed once upon creation. Org-level keys generally unavailable. | `https://docs.sarvam.ai` (search hit: Auth docs) | VERIFIED |
| Auth header (native APIs) | `api-subscription-key: <YOUR_SARVAM_API_KEY>` (strictly required for Speech, Translation, Dubbing, Doc AI). | `https://docs.sarvam.ai` (search hit: Auth docs) | VERIFIED |
| Auth header (`/v2/chat/completions`) | Accepts `api-subscription-key: <KEY>` (primary) **or** `Authorization: Bearer <KEY>` (OpenAI-compatible). | `https://docs.sarvam.ai` (search hit: V2 Chat Completions) | VERIFIED |
| Base URL (core APIs) | `https://api.sarvam.ai/` (e.g., `/speech-to-text`, `/text-to-speech`, `/translate`, `/transliterate`, `/text-lid`). | `https://docs.sarvam.ai` (search hit: API Reference) | VERIFIED |
| Base URL (Token Factory / LLM) | `https://api.sarvam.ai/v2` (e.g., `POST /v2/chat/completions`, `POST /v2/embeddings`). Legacy `v1` exists for Sarvam models only. | `https://docs.sarvam.ai` (search hit: V2 Chat Completions) | VERIFIED |
| Signup credits | Every verified user receives **₹100 in free universal credits** upon signup; credits never expire. | `https://docs.sarvam.ai` (search hit: Pricing) | VERIFIED |
| Plans & billing currency | Billed in **INR (₹), excluding GST**. Tiers: Pay-as-you-go (₹0/mo), Pro (₹9,999/mo), Growth (₹49,999/mo), Business (₹1,99,999/mo), Enterprise (custom). | `https://docs.sarvam.ai` (search hit: Pricing) | VERIFIED |
| Official Python SDK | Package `sarvamai` on PyPI (`pip install sarvamai`). Recent versions observed around `0.1.21`–`0.1.28+`. **Inference:** For 3 thin endpoints in FastAPI, plain async `httpx` is simpler, easier to timeout/retry, and avoids SDK version drift. | `https://pypi.org/project/sarvamai/` | VERIFIED |
| Official JS/TS SDK | Package `sarvamai` on npm (`npm install sarvamai`). Not needed for RIPPLE since key lives server-side only. | `https://docs.sarvam.ai` (search hit: SDKs) | VERIFIED |
| Rate limit model | Enforced **per-account** (all keys share one pool) via continuous-replenishment token bucket. | `https://docs.sarvam.ai` (search hit: Rate Limits) | VERIFIED |
| STT rate limits (REST / WS) | Pay-as-you-go: **150 req/min**; Pro: 200; Growth: 1,000; Business: 4,000. Batch STT (Pay-as-you-go): **20 req/min** (poll ~3 s). | `https://docs.sarvam.ai` (search hit: Rate Limits) | VERIFIED |
| LLM / TTS rate limits | Documented as plan-based; **exact Pay-as-you-go RPM/TPM values not published in retrieved snippets**. Check Dashboard → *Rate Limits*. *(Unofficial source `freeinferencing.com` claims ~40–60 RPM baseline.)* | `https://docs.sarvam.ai` (search hit: Rate Limits) | UNVERIFIED |
| Exhausted quota error | HTTP **`402`** (`insufficient_quota_error` — "No credits available"). | `https://docs.sarvam.ai` (search hit: Error Codes) | VERIFIED |
| Rate limit / capacity errors | HTTP **`429`** / **`503`**: `rate_limit_exceeded_error`, `model_rate_limit_exceeded_error`, `seat_budget_exhausted_error`, `audio_duration_busy_error`. | `https://docs.sarvam.ai` (search hit: Error Codes) | VERIFIED |
| Hackathon dates & format | **Year-End Hackathon**, online build sprint **Dec 25 – Dec 30**. Solo or teams up to **4 builders**. | `https://sarvam.ai` (search hit: Year-End Hackathon) | VERIFIED |
| Track details | **Resolution Track 02: "Hit the Gym"** — build a fitness or health habit app using Sarvam AI stack. 1 winner per track (mystery reward). | `https://sarvam.ai` (search hit: Year-End Hackathon) | VERIFIED |
| Hackathon scoring | **10%** live leaderboard + **90%** qualitative judge review. Leaderboard (100 pts): Progress (up to 25: Started 5, Building 15, Shipped 25), Build with Sarvam (up to **30**: 10 pts × unique Sarvam product verified in public repo, cap 3), Build Streak (up to **15**: 3 pts/day × 5 days), Share/Socials (up to **20**: 10 pts × 2 posts tagging `@SarvamAI` & `@SarvamForDevs`). | `https://sarvam.ai` (search hit: Year-End Hackathon) | VERIFIED |
| Hackathon submission rules | Public GitHub repo with commits calling Sarvam APIs; README with setup instructions; working live link or demo video; submit updates via official forms by **Dec 30**. | `https://sarvam.ai` (search hit: Year-End Hackathon) | VERIFIED |
| Hackathon special credits / expiry / special endpoints | **Not documented** on retrieved official pages. Check Discord / registration email for any participant credit voucher or special endpoint. | `https://sarvam.ai` | UNVERIFIED |

> **Note on URLs:** All `docs.sarvam.ai` and `sarvam.ai` facts above were accessed via web search on **2026-12-23** against indexed official pages. Redirect wrappers from search are not copied verbatim; check the exact path slugs directly in `docs.sarvam.ai` when inspecting interactive OpenAPI schemas.

---

## 3. STT Findings

### Model, Endpoint & Parameters

- **Endpoint:** `POST https://api.sarvam.ai/speech-to-text` (multipart/form-data). Legacy `/speech-to-text-translate` is **deprecated** in favor of `mode="translate"` on `saaras:v4`. *(Source: `docs.sarvam.ai`, 2026-12-23, VERIFIED)*
- **Recommended Model:** `saaras:v4` (default on REST). Legacy `saarika` models superseded. *(VERIFIED)*
- **Key Request Parameters:**
  - `file` (required, binary multipart): Audio file.
  - `model` (optional, string): `"saaras:v4"` (default).
  - `language_code` (optional, string): BCP-47 tag. **Tamil = `"ta-IN"`**, **English = `"en-IN"`** (Global English profiles also noted in v4). **Auto-detect = `"unknown"`** on REST *(conflict note: streaming uses `"auto"`)*. *(VERIFIED)*
  - `mode` (optional, string, `saaras:v4`):
    - `"transcribe"` — standard original-language script (default).
    - `"translate"` — speech directly to English text. *(Inference: useful only as a fallback/comparison; **skip as primary** because RIPPLE wants spoken Tamil/Tanglish food names preserved for user verification and alias resolution.)*
    - `"verbatim"` — exact word-for-word retaining fillers & unnormalized spoken numbers.
    - `"translit"` — fully romanized (Latin script) phonetic output.
    - `"codemix"` — **recommended for RIPPLE**: keeps Tamil words in Tamil script and English words in Latin script (native Tanglish). *(VERIFIED)*
  - `keyterms` (optional, list of strings, `saaras:v4`): Up to **50** domain-specific terms to bias recognition (ideal for `"idli"`, `"dosa"`, `"sambar"`, `"paneer"`, `"dumbbells"`, `"chapati"`, `"curd"`). *(VERIFIED)*
  - `with_timestamps` (optional, bool): Requests word/token-level timing data. *(VERIFIED)*
  - `input_audio_codec` (optional, string): Required only for raw `pcm_s16le` (16-bit LE, mono, 16 kHz). Otherwise codec is auto-detected. *(VERIFIED)*
- **Response Schema:** JSON with `request_id` (str), `transcript` (str), `language_code` (str), `language_probability` (float), and optional `timestamps` (words, `start_time_seconds`, `end_time_seconds`). *(VERIFIED)*
- **Recommended Sample Rate:** **16 kHz** optimal; **8 kHz** telephony supported natively without upsampling. Recommended channel count: mono for `pcm_s16le` (not specified for container formats — **UNVERIFIED**). *(VERIFIED for sample rate)*
- **Max Duration (Sync REST):** **30 seconds** per request. *(VERIFIED)*
- **Batch API (Long-form):** Up to **2 hours** per file (asynchronous). Not needed for push-to-talk. *(VERIFIED)*
- **Streaming / WebSocket STT:** Exists (no strict per-session duration limit; uses `"auto"` for auto-detect). Out of scope per RIPPLE architecture rules. *(VERIFIED)*
- **Pricing (Pay-as-you-go):** **₹0.49/min** (billed per second; ~₹30/hr baseline). Diarization variants higher (~₹0.59/min). *(Unofficial aggregator `dograh.com` / `smallest.ai`; verify on Dashboard Pricing page — UNVERIFIED on `docs.sarvam.ai`)*
- **Latency (5–10 s clip):** **Not documented** on official docs. **UNVERIFIED** (needs live test).

### Format Compatibility Table

| Format / Container | Accepted by Sync REST? | Notes | Source (accessed 2026-12-23) |
| :--- | :--- | :--- | :--- |
| `audio/webm` (Opus — Chrome/Android `MediaRecorder`) | **YES** (`webm`: `audio/webm`, `video/webm`) | Auto-detected. **Still live-test** Chrome's `audio/webm;codecs=opus` header/filename quirks. | `docs.sarvam.ai` (VERIFIED) |
| `audio/mp4` / `audio/x-m4a` (AAC — iOS Safari `MediaRecorder`) | **YES** (`mp4`, `x-m4a`, `aac`, `x-aac`) | Auto-detected. **Still live-test** iOS Safari fragmented MP4 container! | `docs.sarvam.ai` (VERIFIED) |
| `audio/wav` (`wav`, `x-wav`, `wave`) | **YES** | Auto-detected. Safest fallback target if `ffmpeg` conversion is needed. | `docs.sarvam.ai` (VERIFIED) |
| `mp3` / `mpeg` (`mpeg`, `mp3`, `mpeg3`, `x-mpeg-3`, `x-mp3`) | **YES** | Auto-detected. | `docs.sarvam.ai` (VERIFIED) |
| `ogg` / `opus` | **YES** | Auto-detected. | `docs.sarvam.ai` (VERIFIED) |
| `flac` / `x-flac` | **YES** | Lossless, auto-detected. | `docs.sarvam.ai` (VERIFIED) |
| `aiff` / `x-aiff`, `amr`, `x-ms-wma` | **YES** | Auto-detected. | `docs.sarvam.ai` (VERIFIED) |
| `pcm_s16le` (raw PCM) | **YES** (with explicit param) | Requires `input_audio_codec="pcm_s16le"`, 16-bit LE, mono, 16 kHz. | `docs.sarvam.ai` (VERIFIED) |

> **Inference:** Keep `ffmpeg` ready as a fallback container remuxer (`-c:a pcm_s16le -ar 16000 -ac 1`) in case iOS Safari's `MediaRecorder` emits a fragmented MP4 or Chrome's `audio/webm;codecs=opus` MIME string triggers a `400` in live testing.

---

## 4. LLM Findings

### Endpoint, Models & Parameters

- **Endpoint (Recommended):** `POST https://api.sarvam.ai/v2/chat/completions` (OpenAI-compatible). Legacy `/v1/chat/completions` exists for Sarvam models only. *(Source: `docs.sarvam.ai`, 2026-12-23, VERIFIED)*
- **Available Sarvam Models:**
  - **`sarvam-105b`** — Flagship MoE, **128K context window**. Reasoning **ON by default** (`reasoning_effort` defaults to `low` / model default; set `"none"` to turn off). Default `temperature`: `1.0` with reasoning on, `0.6` with reasoning off. *(VERIFIED)*
  - **`sarvam-105b-conversations`** — Conversational variant post-trained for real-time dialogue/voice agents, **32K context window**. Reasoning **permanently OFF** (accepts `reasoning_effort` param but ignores it). Default `temperature`: `0.6`. Default `max_tokens`: `2048`. *(VERIFIED)*
  - **Other V2 Token Factory models (open-weight):** `glm5.3`, `glm5.3-flash`, `gemma4`, `deepseekv4.1-flash-1017`, `deepseekv4.1-flash-1214` (plus provisioned `deepseekv4-pro`, `kimi-k3.1-pro`). *(VERIFIED)*
- **Reasoning / `<think>` Trace Handling:**
  - Parameter: `reasoning_effort` (`"none"`, `"low"`, `"medium"`, `"high"`, `"max"`).
  - When enabled, reasoning trace is returned in `choices[].message.reasoning_content` (and counts toward `max_tokens` and billing!). **Strip/ignore `reasoning_content`** — only parse `choices[].message.content`.
  - **Recommendation for RIPPLE:** Use **`sarvam-105b-conversations`** (or `sarvam-105b` with `reasoning_effort="none"`) for extraction to cut latency, save tokens, and avoid reasoning-trace leaks. *(VERIFIED behavior; recommendation is inference)*
- **Structured Output Support:**
  - `response_format: {"type": "json_schema", "json_schema": {...}}` — documented as supported on Sarvam V2 chat completions. *(VERIFIED)*
  - `response_format: {"type": "json_object"}` — basic valid-JSON mode without rigid schema enforcement. *(VERIFIED)*
  - Tool/function calling also supported. *(UNVERIFIED on `docs.sarvam.ai` directly — cited by third-party `getmaxim.ai`)*
- **Sampling & Reproducibility:**
  - `temperature`: `0`–`2` (docs advise adjusting `temperature` OR `top_p`, not both).
  - `seed`: Documented as supported for deterministic sampling (exact reproducibility guarantee **UNVERIFIED** without live test).
  - `max_tokens`: Supported; defaults to `2048` on `sarvam-105b-conversations`.
  - `stream`: OpenAI-compatible SSE streaming supported.
- **Pricing (`sarvam-105b` & `sarvam-105b-conversations`, excl. GST):**
  - Input: **₹10.00 / 1M tokens**
  - Cached Input: **₹0.25 / 1M tokens** (prefix reuse)
  - Output (including reasoning): **₹25.00 / 1M tokens** *(VERIFIED)*
- **Tamil / Tanglish / Tamil number word accuracy (`"மூணு"`, `"moonu"`, `"ரெண்டு"`):** **Not documented** quantitatively. **UNVERIFIED** (needs live test on the 10 utterances).
- **Latency (~300 in / ~150 out):** **Not documented**. **UNVERIFIED** (needs live test).
- **Health/fitness safety filter / refusal behavior (e.g., pain/injury text):** **Not documented**. **UNVERIFIED** (needs live test on utterance #6).

### Structured-Output Strategy Recommendation

**Recommended pattern (belt-and-suspenders, 3 layers):**
1. **API layer:** Send `model="sarvam-105b-conversations"`, `temperature=0`, `max_tokens=512`, and `response_format={"type": "json_schema", "json_schema": {"name": "ripple_extraction", "strict": True, "schema": RIPPLE_SCHEMA}}`.
   - *Justification:* Native `json_schema` is documented, eliminates markdown fences/preamble, and `sarvam-105b-conversations` avoids wasted reasoning tokens/latency.
   - *Fallback if live test rejects `strict: true` or emits bad enum values:* Downgrade to `response_format={"type": "json_object"}` + put the exact closed JSON schema and 2 concise Tanglish few-shot examples in the system prompt.
2. **Parsing & validation layer:** Strip any stray ` ```json ` fences, parse with `json.loads()`, and validate strictly with **Pydantic v2** (`extra="forbid"`, Literal/Enum types, bounded numeric ranges). Never trust raw LLM JSON.
3. **Human-in-the-loop fallback:** On `ValidationError` or timeout, perform **at most 1 repair retry** (or fall back directly to manual input / editable confirmation card).

---

## 5. TTS Findings

- **Endpoints:**
  - REST: `POST https://api.sarvam.ai/text-to-speech` (returns JSON with `request_id` and `audios`: array of base64-encoded audio strings). *(VERIFIED)*
  - HTTP Stream: `POST https://api.sarvam.ai/text-to-speech/stream` *(VERIFIED)*
  - WebSocket: `GET https://api.sarvam.ai/text-to-speech/ws` *(VERIFIED)*
- **Models:**
  - **`bulbul:v4-flash`** (latest/recommended): 200+ persona voices in `<name>_<language>_<style>` format. Tamil has a **narrow roster (~3 personas)**; exact Tamil persona ID strings are **UNVERIFIED** (check Dashboard/TTS docs voice list before coding). Default if speaker omitted: `shubh_enhi_ads`. *(VERIFIED)*
  - **`bulbul:v3`** (API default if `model` omitted): 37 named speakers. **Tamil (`ta-IN`) recommended speakers:** `ratan`, `rohan`, `ishita`, `ritu`. *(VERIFIED)*
- **Languages:** 11 languages (10 Indian languages including **`ta-IN`** + **`en-IN`**). Natively handles code-mixed text (Tanglish) without accent shifts. *(VERIFIED)*
- **Key Parameters:**
  - `text` (required, str): Text to synthesize.
  - `language_code` (required in REST, str): e.g., `"ta-IN"`, `"en-IN"`. *(**Conflict note:** Some SDK wrappers/WebSocket docs name this `target_language_code`. Verify exact REST JSON field name on first live call.)*
  - `model` (optional, str): `"bulbul:v4-flash"` or `"bulbul:v3"`.
  - `speaker` (optional, str | null): Speaker name / persona ID.
  - `pace` (optional, float): **`0.5` to `2.0`** (default `1.0`). Out-of-range returns HTTP `400`. *(VERIFIED)*
  - `speech_sample_rate` (optional, int): `8000`, `16000`, `22050`, `24000`, `32000`, `44100`, `48000` Hz. *(Exact parameter name `speech_sample_rate` marked `# UNVERIFIED` in wrapper — confirm in live OpenAPI schema.)*
  - `output_audio_codec` (optional, str): `wav` (REST default), `mp3` (streaming/WS default), `flac`, `aac`, `linear16`, `mulaw`, `alaw`, `opus`. *(VERIFIED)*
  - `enable_preprocessing` (optional, bool, default `false`): Normalizes English words, numbers, dates, currency, and mixed-script tokens. *(**Conflict note:** Docs note `bulbul:v3` handles normalization automatically while `bulbul:v4-flash` exposes `enable_preprocessing` explicitly.)*
  - Additional model-dependent controls: `pitch`, `loudness`, `temperature`. *(VERIFIED)*
- **Character Limits:**
  - REST: **2,500 chars/request**
  - HTTP Stream: **3,500 chars/request**
  - WebSocket: **2,500 chars/message** *(VERIFIED)*
- **Mixed-script & `₹62`, `28 minutes`, `3 sets × 10 reps`:** Documented as handling code-mixed text and normalizing numbers/currency when preprocessing is active. **Actual Tamil pronunciation quality is UNVERIFIED** (needs live listen test). *Practical tip:* Deterministic code can also render spoken-friendly text (e.g., `"62 rupees"`, `"28 nimisham"`) if TTS misreads `₹` or `×`.
- **Pricing (Pay-as-you-go):** `bulbul:v4-flash`: **₹2.00 / 1,000 chars**; `bulbul:v3`: **₹3.00 / 1,000 chars**. *(Unofficial aggregator `dograh.com`; verify on Dashboard — UNVERIFIED on `docs.sarvam.ai`)*
- **Latency:** **Not documented**. **UNVERIFIED**.
- **Caching permission:** No explicit prohibition found in retrieved Terms/EULA; users own outputs ("Your Content"). Confirm before long-term redistribution. *(UNVERIFIED)*

---

## 6. Other Capabilities

| Capability | Endpoint / Model | Key Limits | Verdict for RIPPLE (5-day build) | Rationale |
| :--- | :--- | :--- | :--- | :--- |
| Translation | `POST /translate` (`mayura:v1`, `sarvam-translate:v1`) | `mayura:v1`: **1,000 chars**, 11 langs (incl. Tamil), modes: `formal`, `modern-colloquial`, `classic-colloquial`, `code-mixed`. `sarvam-translate:v1`: **2,000 chars**, 22 langs. | **MAYBE** | Useful only if we want to translate UI/explanations between EN↔TA deterministically; otherwise keep copy templated or LLM-paraphrased. |
| Transliteration | `POST /transliterate` | **1,000 chars/request**, bidirectional Indic ↔ Latin script. | **MAYBE** | Helpful as a fallback in the deterministic food resolver (e.g., converting `இட்லி` → Roman script to match `"idli"` aliases). |
| Language ID | `POST /text-lid` | **1,000 chars/request**, returns language code (`ta-IN`) + script code (`Taml`/`Latn`). | **SKIP** | STT (`saaras:v4`) already returns `language_code` + `language_probability`. |
| Voice Agents (Samvaad) | Managed voice-agent platform | Platform-level | **SKIP** | RIPPLE uses push-to-talk + deterministic planner + confirmation card, not autonomous phone calls. |
| Embeddings | `POST /v2/embeddings` (`embeddinggemma-2`) | 768-dim, up to 8,192 tokens/string. | **SKIP** | Deterministic alias dictionary + fuzzy matching is faster, auditable, and zero-cost for a small hackathon food DB. |

---

## 7. Privacy and Consent Wording

### Verified Data Handling Facts
- **Data residency:** Complete data residency in **India**; DPDP Act 2023 compliance (Sarvam acts as Data Fiduciary); **ISO 27001:2022** certified and **SOC 2 Type II** attested. *(Source: `sarvam.ai` Trust Center, 2026-12-23, VERIFIED)*
- **Ownership & training:** Users retain ownership of inputs/outputs ("Your Content"). Official terms state Sarvam **will not use customer content to train AI models unless explicit opt-in consent** is provided. *(Source: `sarvam.ai` legal terms, 2026-12-23, VERIFIED)*
  - **Source conflict:** An unofficial summary (`freeinferencing.com`) asserts free-tier developer inputs may be logged/used for service improvement unless overridden. **Action:** Inspect `Settings → Workspace → Data policy` in your Sarvam Dashboard and set retention to **0 days (Zero Data Retention)** if available on your plan.
- **Retention controls:** Configurable per workspace (`Settings → Workspace → Data policy`) from **0 days (no retention)** up to 24 months (730 days) for Model APIs. *(Document AI defaults to 45 days; not used by RIPPLE.)* *(VERIFIED)*
- **DPA & Privacy Policy:** Standard Terms of Service, Privacy Policy, EULA, and DPDP-compliant DPA exist on `sarvam.ai`. Contact: `privacy@sarvam.ai`. *(VERIFIED)*

### Recommended Consent Screen Wording (Copy-Paste Ready)
> **Before you use voice or AI parsing:**  
> Audio clips and meal/workout text you submit are sent from RIPPLE's server to **Sarvam AI** (hosted in India) for speech transcription, structured parsing, and optional voice playback. RIPPLE never exposes API keys to your browser and asks you to confirm every extracted item before updating your plan. Please avoid sharing sensitive personal details or medical records.  
> [Sarvam AI Privacy Policy & Terms](https://www.sarvam.ai/privacy-policy) *(verify exact live link before shipping)*  
> `[ ] I consent to sending my voice/text inputs to Sarvam AI for processing.`

---

## 8. Limits Cheat-Sheet

| Limit | Value | Scope | Status |
| :--- | :--- | :--- | :--- |
| STT max audio duration (sync REST) | **30 seconds** | `POST /speech-to-text` | VERIFIED |
| STT max audio duration (Batch) | **2 hours** | Batch STT API (async) | VERIFIED |
| STT max file size (sync REST) | **Not verified on `docs.sarvam.ai`** *(unofficial source cites 25 MB; HTTP `413` on exceed)* | `POST /speech-to-text` | UNVERIFIED |
| STT keyterms cap | **50 terms** | `saaras:v4` | VERIFIED |
| STT rate limit (Pay-as-you-go) | **150 req/min** (REST/WS), **20 req/min** (Batch) | Per-account pool | VERIFIED |
| LLM context window | `sarvam-105b`: **128K**; `sarvam-105b-conversations`: **32K** | Token Factory V2 | VERIFIED |
| LLM default `max_tokens` | **2,048** (`sarvam-105b-conversations`) | Includes reasoning tokens if enabled | VERIFIED |
| LLM rate limit (Pay-as-you-go) | **Not verified on `docs.sarvam.ai`** *(unofficial cites ~40–60 RPM)* | Per-account pool | UNVERIFIED |
| TTS max input length | **2,500 chars** (REST & WS); **3,500 chars** (HTTP stream) | Per request/message | VERIFIED |
| TTS `pace` range | **0.5 to 2.0** (default `1.0`) | HTTP `400` outside range | VERIFIED |
| Translate / Transliterate char limit | `mayura:v1`: **1,000**; `sarvam-translate:v1`: **2,000**; `/transliterate`: **1,000** | Per request | VERIFIED |
| Language ID char limit | **1,000 chars** | `POST /text-lid` | VERIFIED |
| Free host timeout considerations | Render/Railway/Fly/Vercel free tiers often cap HTTP requests at **10–30 s**. **Inference:** Enforce explicit server timeouts (`STT: 15s`, `LLM: 12s`, `TTS: 10s`) and never chain STT+LLM+TTS in a single blocking HTTP request. | Deployment | Inference |

---

## 9. Live Test Results

**Status: VERIFIED LIVE (2026-12-24)** via `scripts/sarvam_smoke_test.py` and `scripts/sarvam_ab_test.py` (no API key printed or committed).

### Observed Results Table

| Endpoint / Test | Status | Latency | Key Observed Behavior |
| :--- | :--- | :--- | :--- |
| **Transliterate** (`POST /transliterate`, `ta-IN` → `en-IN`) | `HTTP 200` (3/3) | 589–831 ms | `இட்லி` → `"Itali"`, `தோசை` → `"Dosa"`, `சாம்பார்` → `"Champaar"`. Response keys: `request_id`, `transliterated_text`, `source_language_code`. **Finding:** Phonetic spellings miss exact aliases — RapidFuzz + curated alias table MUST remain primary. |
| **TTS** (`POST /text-to-speech`, `bulbul:v3`, `ratan` & `ishita`) | `HTTP 200` (4/4) | 1,284–2,423 ms | **Both** `language_code` and `target_language_code` returned `HTTP 200`. Response keys: `audios`, `request_id`. Generated `.wav` sizes: `154,336`–`233,362` bytes (saved in `scripts/smoke_out/` for manual listening). |
| **LLM** (`POST /v2/chat/completions`, `sarvam-105b-conversations`) — Run A (`json_schema`, `strict=False`, no schema in prompt) | `HTTP 200` (10/10) | p50 **486.7 ms** | **7/10** valid JSON & Pydantic pass; 0 reasoning leaks. Failed #01/#04/#10 with whitespace stall after `"pain": `. |
| **LLM** (`POST /v2/chat/completions`, `sarvam-105b-conversations`) — Run B (**`json_object` + full schema + 2 Tanglish few-shot examples**) | `HTTP 200` (10/10) | p50 **324.5 ms** | **10/10** valid JSON, **10/10** strict Pydantic v2 pass, 0 reasoning leaks. Accurate on `"moonu"` → `3.0`, `"70 rupees"` → `budget_inr=70`, `"5 hours"` → `sleep_hours=5.0`, `"legs romba sore"` → `soreness`, `"shoulder hurts"` → `pain` (zero refusal), `"some biryani"` → `qty=null` + clarification. *Minor quirk:* #01 grouped `"rice dal curd"` into 1 item (add "one item per food" rule + resolver split). |
| **STT** (`POST /speech-to-text`, `saaras:v4`, `mode="codemix"`) — >30 s `.mp3` | `HTTP 400` (3/3) | 313–879 ms | Error: `{"error":{"message":"Audio duration exceeds the maximum limit of 30 seconds. Please use the batch API for longer audio files.","code":"invalid_request_error",...}}`. Repeated `keyterms` failed with: `"'keyterms' must be a valid JSON array of strings."` **Confirmed:** `keyterms` MUST be sent as `json.dumps([...])`. |
| **STT** (`POST /speech-to-text`, `saaras:v4`, `mode="codemix"`, `keyterms=json.dumps(...)`) — `.wav` round-trip | `HTTP 200` | 2,651.6 ms | Keys: `request_id`, `transcript`, `language_code`, `language_probability`. Perfect character-for-character Tanglish round-trip: `"உங்க dinner budget ₹62. இன்னைக்கு workout 28 minutes."` (`language_code="ta-IN"`, `language_probability=1.0`). |

### Still Pending (Needs Real Phone/Browser Mic + Human Ears)
1. Real Chrome `audio/webm;codecs=opus` and iOS Safari `audio/mp4` `MediaRecorder` uploads to `POST /speech-to-text`.
2. Manual listening check of generated `.wav` files in `scripts/smoke_out/` to verify audible pronunciation of `₹62` and `28 minutes`.
3. `bulbul:v4-flash` Tamil persona ID check (only `bulbul:v3` `ratan`/`ishita` were live-tested).

---

## 10. Recommended Integration Design (FastAPI)

### Endpoint Flow (Split Requests — Never Chain in One Blocking Call)
1. `POST /api/voice/transcribe` — Accepts browser audio upload (≤29 s, ≤10 MB guard) → optional `ffmpeg` remux only if Sarvam rejects container/MIME → calls `POST /speech-to-text` (`model="saaras:v4"`, `mode="codemix"`, `language_code="ta-IN"` or `"unknown"`, `keyterms=RIPPLE_KEYTERMS`) → returns `{ transcript, language_code, language_probability }` so the user can edit/verify text immediately.
2. `POST /api/parse` — Accepts confirmed/edited transcript text → calls `POST /v2/chat/completions` (`model="sarvam-105b-conversations"`, `temperature=0`, `max_tokens=512`, `response_format={"type":"json_object"}` + schema + 2 Tanglish few-shots — *live-verified 10/10 pass, p50 324.5 ms; preferred over `json_schema strict=False` which stalled 3/10*) → Pydantic strict validation → deterministic food/constraint resolver → returns confirmation card payload (with `needs_clarification` chips).
3. `POST /api/confirm` — Deterministic state update + deterministic planner + diff + "why" explanation (zero Sarvam calls required for core correctness).
4. `POST /api/tts` (optional, lazy/on-click) — Accepts deterministic explanation text (≤2,500 chars) → checks in-memory/SQLite SHA-256 cache (`(text, model, speaker, language_code)`) → calls `POST /text-to-speech` → returns audio bytes (`audio/wav` or `audio/mpeg`).

### Retries, Timeouts & Error Taxonomy
- **Timeouts (`httpx.Timeout`):** Connect `5.0s`; Read: STT `15.0s`, LLM `12.0s`, TTS `10.0s`.
- **Error mapping:**
  - `400` / `413` / `422` → **Do not retry.** Log `request_id`; for STT `400`/`413`, show "Recording format/length rejected — please type or keep under 30 s."
  - `402` (`insufficient_quota_error`) → **Do not retry.** Circuit-break Sarvam calls and switch UI cleanly to manual input mode with a banner.
  - `429` (`rate_limit_exceeded_error`, `model_rate_limit_exceeded_error`, `audio_duration_busy_error`) & `502`/`503` → **1 retry** with jittered backoff (`1.0s` + random `0–0.5s`) within host timeout budget; then fall back.
  - Pydantic `ValidationError` on LLM output → **1 retry** or return editable manual confirmation card.
- **CORS:** All Sarvam calls happen **strictly server-side** (FastAPI). Sarvam intentionally blocks browser CORS requests to protect API keys. *(Source: `docs.sarvam.ai`, 2026-12-23, VERIFIED)*

---

## 11. Draft Thin Client Wrappers

> All wrappers use plain `httpx.AsyncClient` and only documented parameters. Parameters requiring confirmation on the live OpenAPI schema are marked `# UNVERIFIED`.

### `sarvam/stt.py`
```python
from __future__ import annotations

import os
from typing import Any
import httpx

SARVAM_BASE_URL = "https://api.sarvam.ai"


async def transcribe_audio(
    audio_bytes: bytes,
    filename: str = "clip.webm",
    content_type: str = "audio/webm",
    *,
    language_code: str = "unknown",  # "ta-IN", "en-IN", or "unknown" (REST auto-detect)
    mode: str = "codemix",  # "transcribe" | "translate" | "verbatim" | "translit" | "codemix"
    model: str = "saaras:v4",
    keyterms: list[str] | None = None,  # max 50 terms on saaras:v4
    with_timestamps: bool = False,
    input_audio_codec: str | None = None,  # only required for raw "pcm_s16le"
    timeout_s: float = 15.0,
) -> dict[str, Any]:
    """Call POST https://api.sarvam.ai/speech-to-text.

    Docs: https://docs.sarvam.ai (Speech-to-Text REST API, accessed 2026-12-23).
    """
    api_key = os.environ["SARVAM_API_KEY"]
    headers = {"api-subscription-key": api_key}

    data: dict[str, Any] = {
        "model": model,
        "language_code": language_code,
        "mode": mode,
        "with_timestamps": str(with_timestamps).lower(),
    }
    if keyterms:
        data["keyterms"] = json.dumps(keyterms[:50])  # VERIFIED 2026-12-24: must be JSON array string (repeated keys return 400)
    if input_audio_codec:
        data["input_audio_codec"] = input_audio_codec

    files = {"file": (filename, audio_bytes, content_type)}

    async with httpx.AsyncClient(timeout=httpx.Timeout(connect=5.0, read=timeout_s, write=timeout_s, pool=5.0)) as client:
        resp = await client.post(
            f"{SARVAM_BASE_URL}/speech-to-text",
            headers=headers,
            data=data,
            files=files,
        )
        resp.raise_for_status()
        return resp.json()
```

### `sarvam/llm.py`
```python
from __future__ import annotations

import os
from typing import Any
import httpx

SARVAM_V2_BASE_URL = "https://api.sarvam.ai/v2"


async def chat_completion(
    messages: list[dict[str, str]],
    *,
    model: str = "sarvam-105b-conversations",  # 32K ctx, reasoning permanently OFF
    temperature: float = 0.0,
    max_tokens: int = 512,
    response_format: dict[str, Any] | None = None,  # {"type": "json_schema", ...} or {"type": "json_object"}
    reasoning_effort: str | None = None,  # "none"|"low"|"medium"|"high"|"max" (ignored by -conversations)
    seed: int | None = None,  # UNVERIFIED: exact determinism guarantee on live endpoint
    timeout_s: float = 12.0,
) -> dict[str, Any]:
    """Call POST https://api.sarvam.ai/v2/chat/completions.

    Docs: https://docs.sarvam.ai (V2 Chat Completions, accessed 2026-12-23).
    """
    api_key = os.environ["SARVAM_API_KEY"]
    headers = {
        "api-subscription-key": api_key,
        "Content-Type": "application/json",
    }

    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if response_format is not None:
        payload["response_format"] = response_format
    if reasoning_effort is not None:
        payload["reasoning_effort"] = reasoning_effort
    if seed is not None:
        payload["seed"] = seed

    async with httpx.AsyncClient(timeout=httpx.Timeout(connect=5.0, read=timeout_s, write=timeout_s, pool=5.0)) as client:
        resp = await client.post(
            f"{SARVAM_V2_BASE_URL}/chat/completions",
            headers=headers,
            json=payload,
        )
        resp.raise_for_status()
        return resp.json()
```

### `sarvam/tts.py`
```python
from __future__ import annotations

import os
from typing import Any
import httpx

SARVAM_BASE_URL = "https://api.sarvam.ai"


async def synthesize_speech(
    text: str,
    *,
    language_code: str = "ta-IN",  # VERIFIED 2026-12-24: HTTP 200 (note: target_language_code also returned 200)
    model: str = "bulbul:v3",  # or "bulbul:v4-flash" once Tamil persona ID is verified
    speaker: str | None = "ratan",  # bulbul:v3 Tamil: ratan, rohan, ishita, ritu
    pace: float = 1.0,  # 0.5 to 2.0
    output_audio_codec: str = "wav",  # wav, mp3, flac, aac, linear16, mulaw, alaw, opus
    speech_sample_rate: int | None = 22050,  # UNVERIFIED: exact REST field name
    enable_preprocessing: bool = True,  # UNVERIFIED: effect on bulbul:v3 vs v4-flash
    timeout_s: float = 10.0,
) -> dict[str, Any]:
    """Call POST https://api.sarvam.ai/text-to-speech (max 2,500 chars).

    Docs: https://docs.sarvam.ai (Text-to-Speech REST API, accessed 2026-12-23).
    Returns JSON containing {"request_id": ..., "audios": ["<base64>"]}.
    """
    if len(text) > 2500:
        raise ValueError("TTS REST limit is 2,500 characters per request.")
    if not (0.5 <= pace <= 2.0):
        raise ValueError("pace must be between 0.5 and 2.0.")

    api_key = os.environ["SARVAM_API_KEY"]
    headers = {
        "api-subscription-key": api_key,
        "Content-Type": "application/json",
    }

    payload: dict[str, Any] = {
        "text": text,
        "language_code": language_code,
        "model": model,
        "pace": pace,
        "output_audio_codec": output_audio_codec,
        "enable_preprocessing": enable_preprocessing,
    }
    if speaker is not None:
        payload["speaker"] = speaker
    if speech_sample_rate is not None:
        payload["speech_sample_rate"] = speech_sample_rate

    async with httpx.AsyncClient(timeout=httpx.Timeout(connect=5.0, read=timeout_s, write=timeout_s, pool=5.0)) as client:
        resp = await client.post(
            f"{SARVAM_BASE_URL}/text-to-speech",
            headers=headers,
            json=payload,
        )
        resp.raise_for_status()
        return resp.json()
```

---

## 12. Risk List (Top 5 for a 5-Day Build)

| # | Risk | Impact | Mitigation / Fallback |
| :--- | :--- | :--- | :--- |
| 1 | **Browser `MediaRecorder` codec quirk** (Chrome `webm;codecs=opus` or iOS Safari fragmented `mp4`) rejected by STT | Voice input fails live during demo | Live-test both browsers Day 1; keep server-side `ffmpeg` conversion to 16 kHz mono WAV ready behind a feature flag. |
| 2 | **LLM returns invalid JSON, drops Tamil numbers (`"moonu"`), or confuses pain vs. soreness** | Broken state update or unsafe workout plan | Use `json_schema` + Pydantic `extra="forbid"`, force ambiguous pain/soreness to `pain` in prompt, always show confirmation card, 1-click fallback to manual input. |
| 3 | **TTS Tamil voice ID mismatch or awkward `₹` / unit pronunciation** | Embarrassing demo audio or HTTP `400` | Default to `bulbul:v3` (`ratan`/`ishita`) after auditioning Day 1; normalize `₹62` → `"62 rupees"` in deterministic text if preprocessing mispronounces symbols. |
| 4 | **Credit exhaustion (`402`) or rate limit (`429`) during testing/judging** | App stops responding | Cache TTS outputs by SHA-256 hash; never auto-call TTS on every render; detect `402`/`429` cleanly and fall back to manual input mode. |
| 5 | **Free-host request timeout (10–30 s)** | Hanging frontend spinner | Split `/transcribe`, `/parse`, and `/tts` into separate endpoints; cap client recordings at 25 s; enforce explicit `httpx` read timeouts. |

---

## 13. Open Questions to Resolve

1. **Hackathon perks:** Does registration provide extra API credits beyond the standard ₹100 signup quota, or any special hackathon endpoint/tier? (Check Discord / email.)
2. **Exact Pay-as-you-go RPM/TPM limits** for `/v2/chat/completions` and `/text-to-speech` on your account (Dashboard → *Rate Limits*).
3. **Exact `keyterms` multipart encoding** on `POST /speech-to-text` (repeated form fields vs. JSON string).
4. **Exact TTS REST field names** (`language_code` vs. `target_language_code`, `speech_sample_rate`) and exact **`bulbul:v4-flash` Tamil persona ID strings**.
5. **Measured latencies** for 5–10 s STT clips, 300-in/150-out LLM extraction, and short TTS clips.
6. **Workspace Data Policy default** on your account (`Settings → Workspace → Data policy`) — confirm whether Zero Data Retention is selectable on Pay-as-you-go.
7. **Sync STT max file size** (exact official limit in MB, and exact error payload for >30 s audio).

---

## 14. Sources List

| Source | Official? | Access Date | Used For |
| :--- | :--- | :--- | :--- |
| `https://docs.sarvam.ai` (Auth, Base URLs, SDKs, Rate Limits, Pricing, Error Codes) | **Official** | 2026-12-23 | Auth header, `/v2`, ₹100 credits, plans, STT RPM, `402`/`429` codes, CORS |
| `https://docs.sarvam.ai` (Speech-to-Text / `saaras:v4`, Batch, Streaming) | **Official** | 2026-12-23 | Modes, `keyterms`, language codes, audio formats, 30 s limit, response schema |
| `https://docs.sarvam.ai` (V2 Chat Completions / `sarvam-105b`, `sarvam-105b-conversations`) | **Official** | 2026-12-23 | Models, context windows, `reasoning_effort`, `response_format`, `temperature`, pricing |
| `https://docs.sarvam.ai` (Text-to-Speech / `bulbul:v3`, `bulbul:v4-flash`) | **Official** | 2026-12-23 | Speakers, `pace` 0.5–2.0, codecs, char limits, `enable_preprocessing`, `audios` schema |
| `https://docs.sarvam.ai` (Translate, Transliterate, Text-LID, Embeddings) | **Official** | 2026-12-23 | `mayura:v1`, `sarvam-translate:v1`, `/transliterate`, `/text-lid`, `embeddinggemma-2` |
| `https://sarvam.ai` (Year-End Hackathon page) | **Official** | 2026-12-23 | Dec 25–30 dates, Track 02 *Hit the Gym*, scoring breakdown, submission rules |
| `https://sarvam.ai` (Trust Center, Privacy Policy, EULA, Workspace Data Policy) | **Official** | 2026-12-23 | India residency, DPDP Act, ISO 27001 / SOC 2, opt-in training, 0-day retention toggle |
| `https://pypi.org/project/sarvamai/` | **Official** | 2026-12-23 | Python SDK package name & versions |
| `dograh.com` / `smallest.ai` | **Unofficial** | 2026-12-23 | STT (₹0.49/min) and TTS (₹2–3/1k chars) per-unit rates (verify on dashboard) |
| `sarv.com` | **Unofficial** | 2026-12-23 | Cited 25 MB sync STT file size / `413` behavior (marked UNVERIFIED) |
| `freeinferencing.com` | **Unofficial** | 2026-12-23 | Claimed 40–60 RPM baseline & free-tier logging note (flagged conflict) |
| `getmaxim.ai` | **Unofficial** | 2026-12-23 | Mentioned tool/function calling support (marked UNVERIFIED) |
