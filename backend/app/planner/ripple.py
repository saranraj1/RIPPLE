from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.context.events import to_local_date
from app.context.snapshot import ContextSnapshot, DEFAULT_DINNER_BUDGET_INR, DEFAULT_TIME_MIN
from app.exercise.planner import build_workout_session, next_rotation_slot
from app.exercise.readiness import AMBER_SORENESS_LEVEL, _safe_int_level, assess_readiness
from app.nutrition.assessment import MIN_COMPLETE_DAYS_7D, assess_nutrition_window
from app.nutrition.kitchen import normalize_kitchen_mode
from app.nutrition.recommendations import suggest_budget_meals, suggest_day_meals
from app.planner.rules import TraceEntry, TraceLog, compute_plan_diff
from app.planner.templates import build_tamil_summary, tts_text_normalizer


def plan_day(
    db: Session,
    snapshot: ContextSnapshot,
    *,
    previous_plan: dict[str, Any] | None = None,
    missed_workout: bool = False,
    kitchen_mode: str | None = None,
    no_fridge: bool | None = None,
) -> dict[str, Any]:
    """Pure deterministic 4-stage Ripple Planner (R1-R10).

    Stage 1 (Gates):      R8 (Pain Exclude) -> R10 (Incomplete Log Gate)
    Stage 2 (Core Adapt): R2 (Readiness Cross-Domain) -> R3 (Gym/Home Swap) -> R9 (Missed Workout)
    Stage 3 (Time Fit):   R1 (Compress Workout + Meal Timing Note)
    Stage 4 (Nutrition):  R7 (Supported Nutrient Boost) -> R4 (Budget Ceiling) -> R5/R6 (Workout vs Rest)
    """
    trace = TraceLog()

    # Assess nutrition window first (for R10 gate + R7 boost)
    nutr_assess = assess_nutrition_window(db, snapshot.user_id, end_date=to_local_date(datetime.now(timezone.utc)), days=7)
    readiness = assess_readiness(snapshot)
    r_level = readiness["level"]
    sore_regions = {
        str(s.get("region", "")).strip().lower()
        for s in snapshot.readiness.soreness
        if isinstance(s, dict)
        and str(s.get("region", "")).strip()
        and _safe_int_level(s.get("level")) >= AMBER_SORENESS_LEVEL
    }

    # --- Stage 1: Safety & Data Integrity Gates ---
    if snapshot.readiness.pain:
        regions = ", ".join(str(p.get("region", "joint")) for p in snapshot.readiness.pain)
        trace.add(
            TraceEntry(
                rule_id="R8",
                domain="safety",
                trigger=f"Active pain flag: {regions}",
                effect="Excluded aggravating risk-tagged exercises. Consult a qualified professional (no rehab prescribed).",
                provenance=snapshot.provenance.get("safety", "user_stated"),
                assumption="Conservative exclusion mapping by joint region.",
            )
        )
    r8_insert_idx = len(trace.entries)

    can_claim_low_intake = nutr_assess["complete_days"] >= MIN_COMPLETE_DAYS_7D
    if not can_claim_low_intake:
        trace.add(
            TraceEntry(
                rule_id="R10",
                domain="nutrition",
                trigger=f"Only {nutr_assess['complete_days']} of 7 days marked complete",
                effect="Suppressed low-intake claims; energy/nutrient nudges gated.",
                provenance="system_inferred",
                assumption=f"Minimum {MIN_COMPLETE_DAYS_7D} complete days required before pattern claims.",
            )
        )

    # --- Stage 2: Cross-domain Readiness, Equipment, Schedule ---
    priority_nutrients = ["protein_g"]
    r2_entry: TraceEntry | None = None
    if r_level in {"amber", "red"}:
        reason_str = ", ".join(readiness["reasons"])
        r2_entry = TraceEntry(
            rule_id="R2",
            domain="cross_domain",
            trigger=f"{reason_str} -> readiness={r_level}",
            effect="Reduced workout volume/fatigue load AND prioritized affordable high-protein recovery dinner.",
            provenance=snapshot.provenance.get("readiness", "user_stated"),
            assumption="Amber: sleep <6.0h or soreness >=3; Red: sleep <4.5h or pain flag.",
        )
        trace.add(r2_entry)
        priority_nutrients = ["protein_g", "calcium_mg"]

    if not snapshot.constraints.gym_ok:
        trace.add(
            TraceEntry(
                rule_id="R3",
                domain="exercise",
                trigger="gym_ok=false",
                effect="Substituted gym-only movements with home_suitable equivalents.",
                provenance=snapshot.provenance.get("gym_ok", "user_stated"),
            )
        )

    if missed_workout:
        trace.add(
            TraceEntry(
                rule_id="R9",
                domain="exercise",
                trigger="Missed previous workout",
                effect="Kept logical focus without adding compensatory sets or volume.",
                provenance="user_stated",
            )
        )

    # --- Build Workout (Stages 1-3 combined deterministically) ---
    workout = build_workout_session(
        db,
        goal=snapshot.goal,
        experience_level=snapshot.experience_level,
        available_time_min=snapshot.constraints.time_min,
        gym_ok=snapshot.constraints.gym_ok,
        equipment=snapshot.constraints.equipment,
        readiness_level=r_level,
        sore_regions=sore_regions,
        pain_items=snapshot.readiness.pain,
        recent_muscles=set(snapshot.recent_muscles),
        preferred_exercises=set(snapshot.preferred_exercises),
    )

    rotation = next_rotation_slot(db, snapshot.user_id)
    workout["rotation"] = rotation
    workout["rotation_slot"] = rotation["slot"]

    override_items = workout.get("override_items") or []
    if override_items:
        names = ", ".join(o["name"] for o in override_items[:3])
        distinct_reasons = list(dict.fromkeys(o["reason"] for o in override_items if o.get("reason")))
        trace.add(
            TraceEntry(
                rule_id="R11",
                domain="exercise",
                trigger=f"Preferred filter override for {len(override_items)} exercise(s): {names}",
                effect=" ".join(distinct_reasons),
                provenance="user_stated",
                assumption="Unselected exercises only appear on safety/equipment/pattern gaps and always notify the user.",
            )
        )

    unmapped_regions = workout.get("unmapped_pain_regions") or []
    if unmapped_regions:
        trace.entries.insert(
            r8_insert_idx,
            TraceEntry(
                rule_id="R8",
                domain="safety",
                trigger=f"Unmapped pain region(s): {', '.join(unmapped_regions)}",
                effect="Could not map pain region to specific risk tags; defaulted to conservative RED active recovery.",
                provenance=snapshot.provenance.get("safety", "user_stated"),
                assumption="Unknown pain regions fail safe to recovery until clarified.",
            ),
        )

    if snapshot.constraints.time_min < DEFAULT_TIME_MIN and r_level != "red":
        if workout.get("time_overrun"):
            r1_effect = (
                f"Trimmed workout to minimum floor ({workout['estimated_min']} min), "
                f"still slightly above {snapshot.constraints.time_min} min budget."
            )
        else:
            r1_effect = (
                f"Compressed workout to {workout['estimated_min']} min"
                + (" using antagonist superset pairing." if workout["superset_applied"] else " by trimming sets/accessories.")
            )
        trace.add(
            TraceEntry(
                rule_id="R1",
                domain="exercise",
                trigger=f"available_time_min={snapshot.constraints.time_min} (< {DEFAULT_TIME_MIN} min baseline)",
                effect=r1_effect,
                provenance=snapshot.provenance.get("time_min", "user_stated"),
                assumption="Superset savings ~30% rest time heuristic when <=30 min.",
            )
        )

    # --- Stage 4: Nutrition ---
    if can_claim_low_intake:
        low_codes = [
            code
            for code, pat in nutr_assess["patterns"].items()
            if pat["status"] == "consistently_low" and code not in priority_nutrients
        ]
        if low_codes:
            priority_nutrients.extend(low_codes[:2])
            trace.add(
                TraceEntry(
                    rule_id="R7",
                    domain="nutrition",
                    trigger=f"Consistently low recorded intake: {', '.join(low_codes[:2])}",
                    effect="Boosted foods rich in supported low-recorded nutrients.",
                    provenance="system_inferred",
                )
            )

    import json
    import math

    from app.db.models import Profile
    from app.nutrition.recommendations import DEFAULT_BREAKFAST_BUDGET_INR, DEFAULT_LUNCH_BUDGET_INR

    b_budget = DEFAULT_BREAKFAST_BUDGET_INR
    l_budget = DEFAULT_LUNCH_BUDGET_INR
    profile_kitchen_mode: str | None = None
    profile_no_fridge = False
    prof = db.get(Profile, snapshot.user_id)
    if prof is not None:
        try:
            standing = json.loads(prof.standing_constraints_json or "{}")
            if isinstance(standing, dict):
                raw_b = standing.get("breakfast_budget_inr")
                raw_l = standing.get("lunch_budget_inr")
                if isinstance(raw_b, (int, float)) and math.isfinite(float(raw_b)) and float(raw_b) >= 0:
                    b_budget = float(raw_b)
                if isinstance(raw_l, (int, float)) and math.isfinite(float(raw_l)) and float(raw_l) >= 0:
                    l_budget = float(raw_l)
                profile_kitchen_mode = standing.get("kitchen_mode")
                profile_no_fridge = bool(standing.get("no_fridge", False))
        except (TypeError, ValueError):
            pass

    km = normalize_kitchen_mode(kitchen_mode if kitchen_mode is not None else profile_kitchen_mode)
    nf = bool(no_fridge) if no_fridge is not None else profile_no_fridge

    if km != "full" or nf:
        flags: list[str] = []
        if km != "full":
            flags.append(f"kitchen_mode={km}")
        if nf:
            flags.append("no_fridge=true")
        trace.add(
            TraceEntry(
                rule_id="R4",
                domain="nutrition",
                trigger=f"Hostel kitchen filter active: {', '.join(flags)}",
                effect=(
                    f"Filtered meals to {'ready-to-eat' if km == 'none' else 'ready + kettle' if km == 'kettle' else 'all'}"
                    f"{' shelf-stable (no fridge)' if nf else ''} foods with zero-stove hostel prep steps."
                ),
                provenance="user_stated",
            )
        )

    dinner = suggest_budget_meals(
        db,
        budget_inr=snapshot.constraints.budget_inr,
        diet_type=snapshot.diet_type,
        allergens=snapshot.allergens,
        priority_nutrients=priority_nutrients,
        meal_slot="dinner",
        user_id=snapshot.user_id,
        kitchen_mode=km,
        no_fridge=nf,
    )

    meals = suggest_day_meals(
        db,
        breakfast_budget_inr=b_budget,
        lunch_budget_inr=l_budget,
        dinner_budget_inr=snapshot.constraints.budget_inr,
        diet_type=snapshot.diet_type,
        allergens=snapshot.allergens,
        priority_nutrients=priority_nutrients,
        dinner_plan=dinner,
        user_id=snapshot.user_id,
        kitchen_mode=km,
        no_fridge=nf,
    )
    if dinner.get("budget_shortfall"):
        trace.add(
            TraceEntry(
                rule_id="R4",
                domain="nutrition",
                trigger=f"budget_inr={snapshot.constraints.budget_inr:g} (shortfall: no affordable meal combo)",
                effect=f"Could not assemble a dinner within ₹{snapshot.constraints.budget_inr:g} for current diet/allergen filters.",
                provenance=snapshot.provenance.get("budget_inr", "user_stated"),
                assumption="Approximate manually seeded prices (user-editable).",
            )
        )
    elif snapshot.constraints.budget_inr < DEFAULT_DINNER_BUDGET_INR:
        trace.add(
            TraceEntry(
                rule_id="R4",
                domain="nutrition",
                trigger=f"budget_inr={snapshot.constraints.budget_inr:g} (< ₹{DEFAULT_DINNER_BUDGET_INR:g} baseline)",
                effect=f"Filtered affordable dinner options totaling ≈ ₹{dinner['approx_price_inr']:g}.",
                provenance=snapshot.provenance.get("budget_inr", "user_stated"),
                assumption="Approximate manually seeded prices (user-editable).",
            )
        )

    if r2_entry is not None and not dinner.get("items"):
        r2_entry.effect = "Reduced workout volume/fatigue load (no affordable dinner combo matched current budget/filters)."

    is_rest_day = r_level == "red" or len(workout["items"]) == 0
    if is_rest_day:
        trace.add(
            TraceEntry(
                rule_id="R6",
                domain="nutrition",
                trigger="Recovery/rest day",
                effect="Did not automatically push extra workout calories.",
                provenance="system_inferred",
            )
        )
    elif dinner.get("items"):
        trace.add(
            TraceEntry(
                rule_id="R5",
                domain="nutrition",
                trigger=f"Workout scheduled ({workout['estimated_min']} min)",
                effect="Positioned high-protein recovery dinner around workout window.",
                provenance="system_inferred",
            )
        )

    diet_label = snapshot.diet_type.replace("_", "-").capitalize()
    preserved = [
        diet_label,
        *[f"No {a}" for a in snapshot.allergens],
        "No compensatory volume",
    ]
    new_plan: dict[str, Any] = {
        "rules_version": snapshot.rules_version,
        "snapshot_hash": snapshot.snapshot_hash,
        "readiness": readiness,
        "constraints": snapshot.constraints.model_dump(),
        "workout": workout,
        "dinner": dinner,
        "meals": meals,
        "preserved": preserved,
    }
    diff = compute_plan_diff(previous_plan, new_plan)
    tamil_summary = tts_text_normalizer(build_tamil_summary(diff, r_level, new_plan))
    new_plan["tamil_summary"] = tamil_summary

    return {
        "plan": new_plan,
        "diff": diff,
        "trace": trace.to_list(),
    }
