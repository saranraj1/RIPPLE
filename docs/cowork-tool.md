# RIPPLE Read-Only Cowork Tool Contract

This document exposes RIPPLE's existing deterministic Python planner (`R1`-`R11`) and nutrition honesty gate (`R10`, `NULL != 0`) as **read-only tools** for **Sarvam Cowork** or any MCP/agent runner.

> **Zero database writes:** Both endpoints below are strictly read-only. They never mutate `Event`, `Plan`, `Profile`, or `Interpretation` tables.

---

## Tool 1 — `simulate_ripple_plan` (`POST /api/plan/simulate`)

Runs a dry-run preview of how RIPPLE adapts both the workout and tonight's dinner for a hypothetical day (sleep, soreness, pain, workout time, dinner budget, gym availability, diet).

### JSON Schema (Input — matches `SimulateRequest` in `backend/app/api/routes/common.py`)

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "time_min": { "type": "integer", "minimum": 10, "maximum": 120 },
    "budget_inr": { "type": "number", "minimum": 20, "maximum": 500 },
    "gym_ok": { "type": "boolean" },
    "sleep_hours": { "type": "number", "minimum": 0, "maximum": 16 },
    "diet_type": { "type": "string", "enum": ["veg", "vegan", "vegetarian", "eggetarian", "non_veg"] },
    "kitchen_mode": { "type": "string", "enum": ["full", "kettle", "none"] },
    "no_fridge": { "type": "boolean" }
  }
}
```

*`"veg"` is normalized to `"vegetarian"` server-side.*

### Example (`curl`, zero database writes)

```bash
curl -sS -X POST "https://ripple-hj5b.onrender.com/api/plan/simulate" \
  -H "Authorization: Bearer <SESSION_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "sleep_hours": 5,
    "time_min": 30,
    "budget_inr": 70,
    "gym_ok": false,
    "diet_type": "eggetarian"
  }'
```

*Authentication (`Authorization: Bearer <SESSION_TOKEN>` or session cookie) is always required.*

---

## Tool 2 — `get_nutrition_gap_rescue` (`GET /api/nutrition/gap-rescue`)

Returns low-cost local food suggestions for nutrients that are genuinely under-logged in the user's rolling 7-day window.

- Enforces **`R10` honesty gate**: blocks deficiency suggestions when complete food days `< 4`.
- Enforces **`NULL != 0`**: missing nutrients stay `null`, never coerced to `0`.
- Marks **Vitamin B12** and **Vitamin D** as not assessable from food logs alone.

### Example (`curl`, zero database writes)

```bash
curl -sS "https://ripple-hj5b.onrender.com/api/nutrition/gap-rescue" \
  -H "Authorization: Bearer <SESSION_TOKEN>"
```

---

## Safety Rules Guaranteed by Both Tools

1. Pain overrides user preferences (`R8 > R11`).
2. Unknown diet types fail closed instead of guessing non-veg items.
3. Missing nutrient fields stay `null` (`NULL != 0`).
4. Prices are explicitly marked approximate and user-editable.
5. **Zero database writes** — callers cannot bypass `ConfirmCard` to alter a user's saved plan or log.
