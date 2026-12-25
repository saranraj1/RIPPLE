# RIPPLE — Executable Feature & Engine Specifications

- **Version:** `1.0.0`
- **Last Updated:** `2026-12-25`
- **Status:** `READY FOR PROTOTYPE`
- **Related Docs:** [PRD.md](PRD.md) · [TRD.md](TRD.md) · [DESIGN.md](DESIGN.md) · [WORKFLOW.md](WORKFLOW.md)

> Every rule threshold, weight, and ratio below is an **engineering assumption** (not a clinical standard) and MUST live as a named constant in code so it is inspectable and tunable.

---

## 1. Sarvam LLM Extraction Contract (Updated from Live A/B Test)

- **Endpoint:** `POST https://api.sarvam.ai/v2/chat/completions`
- **Model:** `sarvam-105b-conversations` (`temperature=0.0`, `max_tokens=512`, `response_format={"type": "json_object"}`)
- **Why not `json_schema` `strict=False`:** Live test on 2026-12-24 hit 3/10 whitespace stalls after `"pain": `. Switching to `json_object` + full schema + 2 Tanglish few-shots achieved **10/10 valid JSON, 10/10 Pydantic v2 pass, p50 324.5 ms**.

### Closed Output Schema (Pydantic v2, `extra="forbid"`)
```json
{
  "intents": ["log_meal" | "set_constraint" | "report_readiness" | "ask_plan"],
  "meal_items": [{"name_as_said": "str", "qty": "float|null", "unit": "str|null", "slot": "breakfast|lunch|dinner|snack|null"}],
  "constraints": [{"type": "time_min|budget_inr|gym_ok|equipment", "value": "float|int|bool|str|null", "scope": "today|this_week|standing", "applies_to": "breakfast|lunch|dinner|workout|null"}],
  "readiness": {"sleep_hours": "float|null", "fatigue": "int(0-10)|null", "soreness": [{"region": "str", "level": "int(0-10)"}], "pain": [{"region": "str"}]},
  "workout_reference": {"muscle": "str|null", "when": "str|null"},
  "needs_clarification": ["str"]
}
```

### Mandatory System Prompt Addition (Fixes Live Test #01 Grouping)
Include in addition to the 2 Tanglish few-shots from `scripts/sarvam_ab_test.py`:
- **`"Emit ONE separate meal_items object per distinct food (e.g. 'rice dal curd' -> 3 separate items: 'rice', 'dal', 'curd'). Never merge multiple dishes into one item unless it is a single named combo like 'idli sambar'."`**
- **`"Do NOT put past workouts (e.g. 'நேத்து chest workout') into readiness.pain. Only actual pain/injury/hurts goes in readiness.pain."`**
- **`"Do NOT put meal names like 'Dinner' or rupee budgets into meal_items."`**

### Repair Policy
1. Strip optional markdown ` ```json ` fences → `json.loads()` → `RippleExtractionProposal.model_validate()`.
2. On failure: **1 repair retry** passing the exact validation error back in a short user message.
3. On 2nd failure: return `{ status: "failed", fallback: "manual", raw_text }` — **never mutate state**.

---

## 2. Deterministic Food Resolver (`interpret/food_resolver.py`)

Pipeline executed **in order** for each `meal_items[i].name_as_said`:

1. **Normalize:** lowercase, strip punctuation/extra spaces, trim Tamil trailing particles if safe.
2. **Compound split fallback:** If exact/alias lookup misses and string contains multiple words (e.g., `"rice dal curd"`), split on `,`, `and`, `+`, or spaces and check whether each sub-token matches a known food (`score >= 90`). If ≥2 match, expand into separate candidate items and flag for user confirmation.
3. **Exact alias match:** Query `food_aliases.alias_normalized == norm`. Return `confidence=100`, `auto_selected=true`.
4. **Offline RapidFuzz (`fuzz.WRatio`):** Score against all aliases.
   - `top1 >= 90` and `(top1 - top2) >= 8` → `auto_selected=true`, `status="resolved"`.
   - `75 <= top1 < 90` OR small margin → `status="ambiguous"`, return top 3 candidates for Confirmation Card.
5. **Lazy cached Transliterate fallback (ONLY if Tamil script detected AND step 4 `< 75`):**
   - Check cache → call `POST /transliterate` (`ta-IN` → `en-IN`, 5s timeout) → re-run RapidFuzz against Latin aliases (because live test proved output is phonetic: `இட்லி` → `"Itali"`, `சாம்பார்` → `"Champaar"`).
   - If Transliterate times out or fails → degrade cleanly to `status="unresolved"`.
6. **Unresolved:** Keep `name_as_said`, `food_id=null`, exclude from nutrient totals, display `"Unrecognized — excluded from totals"` on Confirmation Card.

---

## 3. Nutrition Calculator & Honesty Rules (`nutrition/calculator.py`, `assessment.py`)

### Constants (Prototype Engineering Assumptions)
```python
MIN_COMPLETE_DAYS_7D = 4        # < 4 complete days => "insufficient_logging"
MIN_MASS_COVERAGE_PCT = 80.0    # < 80% food mass with non-NULL nutrient => "insufficient_data"
LOW_RATIO_THRESHOLD = 0.75      # avg / ref < 0.75 on complete days => "below_reference"
NON_ASSESSABLE_NUTRIENTS = ("vit_b12_mcg", "vit_d_mcg")
```

### NULL-Safe Math (Per Nutrient `k`)
For all resolved `meal_items` on date `d`:
```text
grams_i = qty_i * food.grams_per_unit
total_mass_g = sum(grams_i for all resolved items)
known_items = [i for i in items if food_nutrients[i, k] is not None]
known_mass_g = sum(grams_i for i in known_items)
lower_bound_k = sum((grams_i / 100.0) * food_nutrients[i, k] for i in known_items)
coverage_pct_k = (known_mass_g / total_mass_g * 100.0) if total_mass_g > 0 else 0.0
```
- **Invariant:** If `known_items` is empty and `total_mass_g > 0`, `lower_bound_k = None` (displayed as `"Unknown — no source data"`, NEVER `0`).
- **Display string:** `"At least {lower_bound:.0f} {unit} {label} ({coverage:.0f}% of logged food mass covered)"`.

### 7-Day Pattern Labels (Exact Enum)
1. `insufficient_logging` — `< 4` days marked `is_complete = true`.
2. `insufficient_data` — mean `coverage_pct_k < 80%` across complete days.
3. `not_assessable` — `vit_b12_mcg` or `vit_d_mcg`.
4. `on_track` — `avg_intake >= reference_value`.
5. `below_reference` — `0.75 <= avg_intake / reference < 1.0`.
6. `consistently_low` — `avg_intake / reference < 0.75` across complete days.

**Mandatory copy rule:** Never output `"deficient"`, `"deficiency"`, `"anemic"`, or `"you need a supplement"`. Always state `"This describes recorded food logs, not blood levels or a medical diagnosis."`

---

## 4. ContextSnapshot Hashing (`context/snapshot.py`)

```python
HASH_EXCLUDED_KEYS = {"as_of", "snapshot_hash", "created_at"}
canonical = json.dumps(strip_keys(snapshot.model_dump(), HASH_EXCLUDED_KEYS), sort_keys=True, separators=(",", ":"))
snapshot_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
```
- **Constraint precedence (strict):** `1. safety_flags` → `2. today` → `3. this_week` → `4. standing` → `5. inferred` → `6. default`.
- **Provenance keys (flat dict):** `time_min`, `budget_inr`, `gym_ok`, `equipment`, `sleep_hours`, `readiness_level`, `pain_flags`, `nutrition_coverage`.

---

## 5. Readiness, Safety & Exercise Selection (`exercise/*`)

### Readiness Heuristic (`readiness.py`)
- **`red`** if ANY `pain` flag active OR `sleep_hours < 4.5` OR `fatigue >= 8`.
- **`amber`** if `sleep_hours < 6.0` OR `fatigue >= 6` OR `max(soreness.level) >= 3`.
- **`green`** otherwise.
- *Disclaimer:* Planning heuristic only, not medical evaluation.

### Safety Rules (`safety.py`)
- **`R8` pain exclusion:** Any exercise whose `risk_tags` intersect `active_pain_regions` is hard-excluded before scoring. (Region mapping example: `"right shoulder"` → `["shoulder_overhead", "shoulder_press"]`.)
- **Beginner caps:** Max 4 sets/exercise, no training-to-failure prescription (target `RIR 2–3`).
- **Soreness ≠ Pain:** Soreness triggers volume reduction (`amber`), never medical exclusion; ambiguous wording always maps to `pain`.

### Experimental Ranking Heuristic `S(e)` (`planner.py`)
```python
LAMBDA_BY_READINESS = {"green": 0.5, "amber": 1.5, "red": 3.0}
T(e) = e.setup_min + (sets * e.work_min_per_set) + ((sets - 1) * e.rest_sec / 60.0)
S(e) = (G(e) * M(e) * P(e) * C(e)) / (T(e) + LAMBDA_BY_READINESS[level] * F(e))
```
- Always label `S(e)` as **experimental engineering heuristic** in UI/README. Explain selections with plain human tags (`compound`, `home-friendly`, `12 min`, `low fatigue`), never raw decimals alone.

### Time Compression (`R1`)
Execute in order until `estimated_time <= available_time_min`:
1. If `available_time_min <= 30`, pair antagonist compound/accessory movements into basic supersets (saves ~30% rest time).
2. Trim accessory sets from `3 → 2` (floor `2`).
3. Drop lowest-`S(e)` accessory exercise.
4. Trim primary compound sets from `4 → 3 → 2` (floor `2` only as last resort).
5. **Hard assert:** Never return a session with `estimated_time > available_time_min`.

### Direct vs. Indirect Volume Accounting
- Primary muscles receive `1.0 × sets` direct volume.
- Secondary muscles receive `e.direct_ratio` (default `0.5 × sets`) indirect volume.

---

## 6. Ripple Rules (`R1`–`R10`) — Deterministic 4-Stage Pipeline

```text
Stage 1 (Gates):      R8 (Pain Exclude) -> R10 (Incomplete Log Gate)
Stage 2 (Core Adapt): R2 (Readiness + Energy Cross-Domain) -> R3 (Gym/Home Swap) -> R9 (Missed Workout)
Stage 3 (Time Fit):   R1 (Compress Workout + Shift Meal Timing if needed)
Stage 4 (Nutrition):  R7 (Supported Nutrient Boost) -> R4 (Budget Ceiling Filter) -> R5/R6 (Workout vs Rest Timing)
```

| Rule | Exact Deterministic Effect |
| :--- | :--- |
| **R8** | Exclude aggravating `risk_tags`; append safety notice trace. |
| **R10** | If `complete_days < 4` OR `coverage_pct < 80`, set `can_claim_low_intake = False` (gates `R7` and energy branch of `R2`). |
| **R2** | If `readiness == "amber"`: cap sets `-25%`, swap high-fatigue lower-body if `legs` sore, AND add `"recovery_protein_energy"` priority tag to nutrition ranker. If `red`: light mobility/recovery session (≤20 min) + recovery-food priority. |
| **R3** | If `gym_ok == False`: hard-filter to `home_suitable == True` and `equipment ⊆ user_equipment`. |
| **R9** | If missed workout logged: keep next logical focus without adding extra sets. |
| **R1** | Compress session to `≤ available_time_min`; if workout time changed by `≥20 min`, note updated pre/post meal timing window. |
| **R7** | For each nutrient with pattern `"consistently_low"` (and `R10` passed), add priority bonus to foods rich in that nutrient. |
| **R4** | Hard-filter meal combinations with `sum(approx_price_inr) <= budget_inr` (fallback: show lowest-cost combo + honest shortfall badge). |
| **R5 / R6** | Workout day (`R5`): tag post-workout protein/carb suggestion. Rest day (`R6`): do not add extra workout calories. |

---

## 7. `PlanDiff` & `WhyTrace` JSON Contract

```json
{
  "diff": {
    "workout_added": [{"id": "db_rdl", "name": "Dumbbell RDL", "sets": 2, "reps": "10-12"}],
    "workout_removed": [{"id": "bb_squat", "name": "Barbell Squat", "reason_rule": "R2"}],
    "workout_modified": [{"id": "db_row", "field": "sets", "from": 3, "to": 2, "reason_rule": "R1"}],
    "workout_duration_min": {"from": 60, "to": 28},
    "dinner_changed": {"from": ["paneer_bhurji", "chapati_3"], "to": ["egg_podimas", "idli_2", "curd"], "price_inr": {"from": 115, "to": 68}},
    "preserved": ["eggetarian_diet", "no_nuts_allergen", "no_compensatory_volume"]
  },
  "trace": [
    {
      "rule_id": "R2",
      "domain": "cross_domain",
      "trigger": "sleep_hours=5.0 (<6.0), soreness=legs(3) -> readiness=amber",
      "effect": "Reduced workout volume and prioritized affordable high-protein recovery dinner.",
      "provenance": "user_stated",
      "assumption": "Amber sleep threshold <6.0h is a prototype heuristic."
    }
  ]
}
```

---

## 8. `tts_text_normalizer()` Spec (`planner/templates.py`)

Before calling `POST /text-to-speech` (`bulbul:v3`), run deterministic symbol normalization so TTS pronounces numbers and units clearly in Tamil/Tanglish:
- `₹(\d+)` → `"\1 rupees"` (or keep `₹` after ear-check confirms `scripts/smoke_out/tts_lang_code_ratan_ta_mix.wav`)
- `(\d+)\s*×\s*(\d+)` → `"\1 sets of \2 reps"`
- `min\b` → `"minutes"`
- Clamp total length to `<= 2500` chars (target `<= 220` chars for fast 1–2s playback).
