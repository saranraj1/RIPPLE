# RIPPLE — UI/UX & Visual Design System

- **Version:** `1.0.0`
- **Last Updated:** `2026-12-25`
- **Status:** `READY FOR PROTOTYPE`
- **Direction:** **Living Plan First** — Minimalist, high-signal, zero dashboard clutter (inspired by calm editorial fitness tools, optimized for a 3-minute hackathon demo).
- **Related Docs:** [PRD.md](PRD.md) · [TRD.md](TRD.md) · [SPECS.md](SPECS.md)

---

## 1. Design Principles

1. **Living Plan First:** The home screen answers *"What should I do today, given how my day is going?"* in one glance — never bury the adaptive plan behind a 5-tab analytics dashboard.
2. **Make the Ripple Obvious:** Before/after changes (`Plan Diff`) and rule provenance (`Why Panel`) are first-class visual artifacts, not hidden inside debug modals.
3. **Radical Epistemic Honesty:** Never fake certainty. `NULL` nutrients, incomplete days, approximate prices, and synthetic Arun demo data always wear clean, calm badges.
4. **Thumb-First Mobile + Clean Desktop:** Push-to-talk `MicBar` sits within thumb reach at the bottom on mobile (`360px+`) and cleanly docked on desktop (`1280px`).
5. **Graceful Degradation:** Voice failures, `402`/`429` limits, or missing mic permissions flip quietly to editable text input and clickable Tanglish sample chips.

---

## 2. Color Tokens & Typography (Tailwind-Ready)

| Token | Hex | Usage |
| :--- | :--- | :--- |
| `canvas` | `#F8F9F7` | Warm off-white page background |
| `surface` | `#FFFFFF` | Cards, Confirmation drawer, Diff panels |
| `surface-muted` | `#F1F3F0` | Preserved/unchanged items, chip backgrounds |
| `ink` | `#141816` | Primary text (high contrast) |
| `ink-muted` | `#5B6660` | Labels, provenance captions, secondary metadata |
| `accent` | `#0F766E` | Deep teal — primary actions, mic active state, RIPPLE brand mark |
| `accent-soft` | `#E6F4F1` | Changed/adapted highlights in Plan Diff |
| `readiness-green` | `#15803D` / `#DCFCE7` | Green readiness badge |
| `readiness-amber` | `#B45309` / `#FEF3C7` | Amber readiness badge + incomplete logging notice |
| `readiness-red` | `#B91C1C` / `#FEE2E2` | Red readiness / `R8` pain safety warning |
| `border` | `#E2E6E3` | Subtle 1px hairline card borders |

**Typography:**
- UI & English: `Inter` (fallback: `system-ui, sans-serif`)
- Tamil Script: `Noto Sans Tamil` (loaded via Google Fonts so `இட்லி`, `தோசை`, `நேத்து` render crisply on Windows & Android)
- Numeric alignment: `tabular-nums` for macros, coverage %, ₹ prices, and workout durations.

---

## 3. Living Plan Wireframe (`/` — Home Screen)

```text
┌────────────────────────────────────────────────────────────────────┐
│ RIPPLE   Your day changes. Your fitness plan adapts.   [Synthetic] │
│ Nav:  [Living Plan]   Nutrition   Train   Progress   Settings      │
├────────────────────────────────────────────────────────────────────┤
│ READINESS: [AMBER — 5h sleep, legs sore]   [30 min] [₹70] [Gym ✓]  │
├─────────────────────────────────┬──────────────────────────────────┤
│ TODAY'S WORKOUT (28 min)        │ DINNER PRIORITY (≈ ₹68 / ₹70)    │
│ • Superset A (2 sets, RIR 2-3)  │ • 2 Egg Podimas        ≈ ₹24     │
│   - DB Floor Press    [-1 set]  │ • 2 Idli + Sambar      ≈ ₹28     │
│   - DB Row            [-1 set]  │ • Curd (1 bowl)        ≈ ₹16     │
│ • Removed: Barbell Squat  [R2]  │ Focus: Recovery Protein  [R2/R4] │
│ [Open in Train →]               │ Approx. price — user editable    │
├─────────────────────────────────┴──────────────────────────────────┤
│ ★ PLAN DIFF & WHY TRACE                      [▶ Listen (தமிழ்)]    │
│   Workout:  60 min → 28 min  (R1, R2)                              │
│   Dinner:   ₹115 → ₹68       (R2, R4)                              │
│   Preserved: Eggetarian diet · No nuts · No compensatory volume    │
│   ▼ R2 (Cross-domain): sleep=5.0h (<6h), soreness=legs(3)          │
│     → Reduced workout volume & prioritized recovery protein dinner │
│   ▼ R1 (Time fit): 30 min limit → antagonist superset compression  │
│   ▼ R4 (Budget): ₹70 ceiling → swapped paneer bhurji for egg/idli  │
├────────────────────────────────────────────────────────────────────┤
│ [Try: "5h sleep, 30 min, ₹70 dinner"]  [Gym Closed]  [Shoulder ⚠]  │
│ [ 🎤 Hold/Tap to Speak (Tamil/EN) ]  [ Type update...      ] [Go]  │
└────────────────────────────────────────────────────────────────────┘
```

---

## 4. Key Component Specs

| Component | Purpose | Required States |
| :--- | :--- | :--- |
| `MicBar` | Push-to-talk recorder (`≤29s`) + text input + 3 clickable sample Tanglish chips | Idle, Recording (with live seconds counter `0–29s`), Transcribing spinner, Editable transcript, Fallback text-only banner (`402`/mic denied) |
| `ConfirmCard` | Modal/bottom-sheet showing parsed meals, constraints, sleep/soreness/pain, ambiguity dropdowns, and `needs_clarification` prompts | Loading, Ambiguous food selector (top 3 candidates), Unresolved badge (`excluded from totals`), Editable qty/unit/budget, **Confirm & Replan** + **Cancel** |
| `PlanDiff` | Side-by-side / stacked diff showing `from → to`, added/removed/modified badges, and `Preserved` chips | Empty (initial baseline plan), Diff active (after replan) with rule ID badges (`R1`–`R10`) |
| `WhyPanel` | Expandable trace list + **Listen (தமிழ்)** button invoking `POST /api/tts` | Collapsed/expanded, Audio loading, Playing (with pause/replay), Cached indicator, Text-only fallback on TTS error |
| `NutritionCard` | Daily macro/micro summary with lower-bound display + mass coverage progress bar | Complete day, Incomplete day amber banner, `NULL` (`"Unknown — no source data"`), Non-assessable (`B12 / Vit D: Not assessable from food logs`) |
| `ConsentModal` | Shown once before the first Sarvam API call | Explicit unchecked checkbox, India residency summary, link to Sarvam Privacy Policy, Accept / Continue manual-only |
| `ReadinessBadge` | Color-coded `Green` / `Amber` / `Red` pill with pain alert icon when `R8` fires | Green, Amber, Red + `"Heuristic, not medical assessment"` tooltip |

---

## 5. Accessibility & UX Guardrails

- Minimum `44×44px` tap targets on mobile (`MicBar`, `Confirm`, `Listen`, set toggles).
- Never rely on color alone: pair readiness & rule badges with text labels and icons (`✓`, `⚠`, `R1`).
- Keep `aria-live="polite"` on the editable transcript and Plan Diff announcement so screen readers notice updates.
- Always show explicit `"Synthetic 7-day history"` pill in the header when viewing Arun's demo session.
