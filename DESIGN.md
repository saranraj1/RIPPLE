# RIPPLE OS — Design System (`DESIGN.md`)

- **Version:** `5.0.0` (RIPPLE OS — Quiet Athletic Operating System)
- **Last Updated:** `2026-12-25`
- **Status:** Implemented in `frontend/`

---

## 1. Visual Direction
**Warm Chalk & Graphite** — a calm, disciplined athletic & mess-hall instrument built for real daily training and food decisions. Combines UI 2's flat tonal layout with selective identity elements from UI 1:
- **Signature Motif (`RippleWaves`):** One monochrome upper-right warm-chalk contour wave with a single subtle amber primary contour, faded smoothly into `#111110`.
- **Quiet Training Voice:** Concise, readiness-grounded daily cue under the greeting (never corny slogans or invented scores).
- **Compact `6px` (`rounded-md`) Geometry:** Across cards, inner rows, scenario chips, and buttons — with the bottom voice/text composer intentionally kept `rounded-full` as the single soft contrast element.
- **Strict Amber Scarcity:** `#E89A3C` is reserved strictly for primary actions (`Check-In Call`, `Update ↑`), active scenario/timer states, meaningful `→` plan deltas, and caution readiness. All decorative icons and timeline dots stay neutral chalk/muted grey.
- **Rule Provenance:** Concise neutral rule IDs (`R1`–`R11`) stay visible inside `Plan Diff & Why` by default; raw SQLite logs, `snapshot_hash`, and gateway status stay behind **`Show reasoning`** (OFF by default).

### Non-Negotiable Honesty & Anti-Slop Rules
- Never display fabricated readiness percentages (`78%`) or fake trendline deltas (`+12% ↑`).
- Show real `Green / Amber / Red` readiness states with explicit deterministic reasons.
- Keep `NULL` as `Unknown` (never `0`) and Vitamin B12 / D as `"Not assessable from food logs"`.
- Distinguish **Data coverage** (how much logged food mass has nutrient data) from **RDA target attainment**.
- Quarantine internal pipeline/model names (`Saaras v4`, `Prism`, `Bulbul v3`, `Document AI`, `Token Factory`, `snapshot_hash`, `R1`–`R11`, SQLite event logs) behind the optional **`Show reasoning`** toggle (OFF by default).

---

## 2. Color Tokens (`frontend/tailwind.config.js`)

| Token | Value | Role |
|---|---|---|
| `canvas` | `#111110` | Main viewport background |
| `rail` | `#141413` | Desktop sidebar rail |
| `surface` | `#181816` | Primary flat tonal cards |
| `surface-inner` | `#22221F` | Nested rows, inputs, controls |
| `surface-muted` | `#151513` | Honest non-assessable cards (`B12`, `Vit D`) |
| `ink` | `#F2F0EC` | Primary chalk text |
| `ink-muted` | `#A3A199` | Secondary labels (≥ 6:1 contrast on `#181816`) |
| `hairline` | `rgba(242, 240, 236, 0.08)` | Subtle structural edge only where needed |
| `sage` | `#7FB069` | Healthy states, complete days, checks |
| `sage-soft` | `#1A2616` | Positive tinted pills |
| `ember` | `#E89A3C` | Signal amber — primary CTAs, active timer, overrides |
| `ember-hover` | `#F0A84E` | Signal amber hover state |
| `danger` | `#E06C62` | Pain exclusions & `Delete All My Data` |

---

## 3. Typography
- **Single Family:** `Plus Jakarta Sans` + `Noto Sans Tamil` fallback — bold tight-tracked headings (`-0.025em`, upright — **no italic serif**), crisp readable body copy, `tabular-nums` alignment on all numbers and timers.
- **No monospace** outside optional `Show reasoning` / technical event diagnostics.

---

## 4. Navigation & Core Surfaces (5 Daily Tabs + Header Profile)
- Desktop (`lg+`): Collapsible left rail (`224px` ↔ `68px` icon rail) with 5 daily tools (`Living Plan`, `Nutrition`, `Hostel Kitchen`, `Train`, `Progress`) and `Profile` pinned in the rail footer alongside the top-right initials avatar.
- Mobile (`< lg`): Fixed 5-item bottom tab bar (`Plan`, `Food`, `Kitchen`, `Train`, `Stats`) — generous spacing, zero horizontal scrolling, ≥ `44px` touch targets. `Profile` lives one tap away in the top-right header avatar.
- Persistent opaque voice/text composer bar above the mobile tab bar (hidden on `Settings` and `Kitchen`).
