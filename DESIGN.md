# RIPPLE — Design System (`DESIGN.md`)

- **Version:** `3.0.0` (Forest-Obsidian Editorial)
- **Last Updated:** `2026-12-25`
- **Status:** Implemented in `frontend/` (synced with Tailwind config & components)

---

## 1. Visual Direction
**Forest-Obsidian Editorial** — calm, warm dark telemetry pairing deep forest-obsidian surfaces with champagne italic serif display typography (`Cormorant Garamond`), sage-green healthy states (`#8AB870`), ember-amber primary CTAs and `R11` overrides (`#E6A44C`), and crisp 1px warm hairline borders.

### Non-Negotiable Honesty Rules
- Never display fabricated readiness percentages (`78%`) or fake trendline deltas (`+12% ↑`).
- Show real `Green / Amber / Red` readiness states with explicit deterministic reasons.
- Keep `NULL` as `Unknown` (never `0`) and Vitamin B12 / D as `"Not assessable from food logs"`.
- Zero heavy stock photos or 3D renders — lightweight CSS hairlines + inline SVG (`RippleWaves`, `ExerciseMotion`, `ProgressView` bars) keep cold loads fast and `360px` mobile readable.

---

## 2. Color Tokens (`frontend/tailwind.config.js`)

| Token | Value | Role |
|---|---|---|
| `canvas` | `#070E0B` | Main viewport background |
| `rail` | `#0A130F` | Desktop sidebar rail |
| `surface` | `#0F1A15` | Primary bento cards |
| `surface-inner` | `#13201A` | Nested rows, inputs, pills |
| `surface-muted` | `#111917` | Honest non-assessable cards (`B12`, `Vit D`) |
| `ink` | `#F3EADA` | Primary warm text |
| `ink-muted` | `#9BA398` | Secondary labels & metadata |
| `champagne` | `#EAD8B7` | Serif headings & hero numbers |
| `hairline` | `rgba(234, 216, 183, 0.14)` | Thin 1px warm borders |
| `sage` | `#8AB870` | Healthy states, complete days, radial rings, checks |
| `sage-soft` | `#132318` | Healthy tinted pills & badges |
| `ember` | `#E6A44C` | Primary CTAs (`Confirm & Replan`, `Listen · தமிழ்`, `Make default`, `Save`, `Mark today complete`), active sidebar hairline, `R11` overrides |
| `ember-hover` | `#F0B562` | Ember hover state |
| `danger` | `#E57368` | `R8` pain exclusions & `Delete All My Data` |

---

## 3. Typography
- **Display Serif:** `Cormorant Garamond` (italic `500/600/700`) + `Noto Sans Tamil` fallback — page titles, hero metrics (`28 min`, `₹53`, `5 / 7`), modal titles.
- **UI Sans:** `Inter` + `Noto Sans Tamil` — body copy, pills, buttons, Tamil script clarity, `tabular-nums` alignment on all numbers.

---

## 4. Navigation & Core Surfaces (5 Working Tabs Only)
1. **Living Plan** — Readiness/constraints strip, 3-column bento (`Workout`, `Dinner`, `Plan Diff & Why` + ember `Listen · தமிழ்`), standing constraint promotion banner, collapsible raw event log.
2. **Nutrition** — 5 hero nutrient honesty cards (`Protein`, `Calcium`, `Iron`, `B12`, `Vit D`), `Macros & Fibre`, `More Micronutrients`, live-count `Quick Food Log`, `7-Day Completeness`.
3. **Train** — `Customize Library` grid/list picker with lightweight SVG `ExerciseMotion` previews, `Swap`, ember-highlighted `R11 · Suggested override` card + `+ Add to preferred`, set toggles, 60s rest timer.
4. **Progress** — Champagne serif KPIs, `7-Day Food Log Consistency`, real-data inline SVG bar chart (`logged_item_count` per day).
5. **Settings** — Centered warm hairline card with `Sarvam API` status pill, `Sarvam AI Consent` (`Revoke` / `Review`), and `Delete All My Data`.
- **Persistent Bottom Dock:** Push-to-talk `MicBar` (live RMS meter) + text input + 3 Tanglish sample chips.
- **Overlays:** `ConsentModal` (ember CTA) & `ConfirmCard` (champagne constraint strip, editable meal rows, ambiguity `<select>`, ember `Confirm & Replan`).
