# RIPPLE — UI/UX & Visual Design System

- **Version:** `2.0.0` *(Updated 2026-12-25 — Obsidian + Volt Athletic Telemetry, matching user-approved mockups)*
- **Last Updated:** `2026-12-25`
- **Status:** `LOCKED & IMPLEMENTED`
- **Direction:** **Obsidian + Volt Telemetry** — Carbon-black canvas, flowing lime-emerald "ripple" wave ribbons, high-contrast electric lime accent, crisp `1px` translucent borders, `tabular-nums`, and balanced `Inter` + `Noto Sans Tamil` typography.
- **Related Docs:** [PRD.md](PRD.md) · [TRD.md](TRD.md) · [SPECS.md](SPECS.md)

---

## 1. Exact Design Tokens

| Token | Value | Usage |
| :--- | :--- | :--- |
| `canvas` | `#080C0B` | Matte obsidian background |
| `rail` | `#0B100F` | Persistent left sidebar rail |
| `surface` | `#101715` | Primary bento cards & modals |
| `surface-inner` | `#141D1A` | Nested exercise/meal/diff rows |
| `surface-muted` | `#13181A` | Non-assessable neutral cards (B12, Vitamin D) |
| `ink` | `#F2F6F4` | Primary text |
| `ink-muted` | `#8C9A94` | Secondary labels, muted strikethrough deltas |
| `volt` | `#C6F94A` | Brand mark, active nav pill, mic button, changed metrics, `Parse`/`Confirm`/`Listen` CTAs (`#0A0F0D` ink) |
| `amber` | `#F5B041` | Amber readiness, Iron insufficient-data ring & pill |
| `danger` | `#F87171` | Removed exercise (`R2`), pain flag (`R8`) |
| `border-subtle` | `rgba(255,255,255,0.08)` | Default hairline card/row borders |
| `border-volt` | `rgba(198,249,74,0.28)` | Active emerald/lime card & input highlights |
| `border-amber` | `rgba(245,176,65,0.35)` | Amber alert card/strip borders |
| `border-danger` | `rgba(248,113,113,0.35)` | Red removal / pain flag borders |

**Typography:** `Inter` + `Noto Sans Tamil` (`tabular-nums` on every metric, duration, ₹ price, percentage, and set/rep prescription).

---

## 2. Core Screens

1. **Living Plan (`/`):** Left sidebar rail (`RIPPLE` wave logo + lime active pill), top bar (date pill + `Synthetic demo` badge), `Living Plan` heading with lime underline, unified Readiness + Constraints strip, 3-column grid (**Workout**, **Dinner**, **Plan Diff & Why** with `▶ Listen · தமிழ்` button), bottom 3 Tanglish chips + glowing lime mic pill dock, and live persisted Day 1 events feed.
2. **Confirm Input (overlay/focused card):** Quoted Tanglish transcript container, 3-column parsed constraint strip (`time_min`, `budget_inr`, `past workout`) + editable meals, green `No pain flag detected` / red pain warning bar, `✦ Confirm & Replan` + `Cancel`.
3. **Honest Nutrition View (`Nutrition` tab):** `Logged intake with honest coverage`, 5-column nutrient cards with SVG radial coverage rings (`Protein`, `Calcium`, `Iron`) and neutral non-assessable cards (`Vitamin B12`, `Vitamin D`), 7-day completeness tile strip, and non-diagnostic footer disclaimer.
4. **Secondary Views (`Train`, `Progress`, `Settings`):** Clean placeholders wired to existing session/consent/delete controls ready for Days 2–4 backend endpoints.

---

## 3. Guardrails & Accessibility

- Minimum `44×44px` tap targets on mobile; responsive collapse at `768px` and `390px` (zero horizontal overflow).
- Wave background SVG uses `pointer-events: none` and respects `prefers-reduced-motion`.
- Never display fake certainty for `NULL` or non-assessable nutrients (`B12`, `Vitamin D`).
- Clearly badge **Arun**'s synthetic preview state (`Synthetic demo`).
