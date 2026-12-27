from __future__ import annotations

import json
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.context.events import to_local_date
from app.db.models import Event, Exercise
from app.exercise.safety import (
    BEGINNER_MAX_SETS,
    active_risk_exclusions,
    is_exercise_safe,
    unmapped_pain_regions,
)

# Experimental engineering heuristic constants (NOT validated physiology)
LAMBDA_BY_READINESS: dict[str, float] = {"green": 0.5, "amber": 1.5, "red": 3.0}
SUPERSET_TRIGGER_MIN = 30
SUPERSET_REST_SAVINGS = 0.30


ROTATION_ORDER: tuple[str, str, str] = ("A", "B", "C")


def _infer_rotation_letter_from_event(payload: dict[str, Any]) -> str | None:
    """Infer rotation slot (A/B/C) from a workout_logged event payload."""
    explicit = str(payload.get("rotation_slot") or payload.get("day_slot") or "").strip().upper()
    if explicit in ROTATION_ORDER:
        return explicit
    return None


def next_rotation_slot(
    db: Session,
    user_id: str,
    *,
    today: date | None = None,
) -> dict[str, Any]:
    """Deterministic guilt-free A -> B -> C -> A rotation from completed workout_logged events.

    Zero-guilt invariant (R9): skipping 1 or 5 days never resets the rotation,
    never adds makeup volume, and never marks a day as failed.
    Fresh users with zero completed workouts start cleanly on Day A.
    """
    ref_today = today or to_local_date(datetime.now(timezone.utc))
    events = db.scalars(
        select(Event)
        .where(Event.user_id == user_id, Event.event_type == "workout_logged")
        .order_by(Event.occurred_at.asc(), Event.id.asc())
    ).all()

    completed_dates: list[tuple[date, str | None]] = []
    seen_days: set[date] = set()
    for ev in events:
        try:
            payload = json.loads(ev.payload_json or "{}")
            if not isinstance(payload, dict):
                payload = {}
        except (TypeError, ValueError):
            payload = {}
        if payload.get("completed") is False:
            continue
        try:
            ev_day = to_local_date(ev.occurred_at)
        except ValueError:
            continue
        if ev_day not in seen_days:
            seen_days.add(ev_day)
            completed_dates.append((ev_day, _infer_rotation_letter_from_event(payload)))

    if not completed_dates:
        return {
            "slot": "A",
            "label": "Day A",
            "last_slot": None,
            "last_completed_date": None,
            "days_since_last": None,
            "missed_day": False,
            "note": "Day A · Next up",
        }

    # Walk distinct completed training days in chronological order so legacy events
    # without an explicit rotation_slot still cycle A -> B -> C -> A deterministically.
    assigned_last: str = "A"
    for idx, (_d, explicit) in enumerate(completed_dates):
        if explicit in ROTATION_ORDER:
            assigned_last = explicit
        else:
            assigned_last = ROTATION_ORDER[idx % len(ROTATION_ORDER)]

    last_day = completed_dates[-1][0]
    days_since = max(0, (ref_today - last_day).days)
    next_idx = (ROTATION_ORDER.index(assigned_last) + 1) % len(ROTATION_ORDER)
    next_slot = ROTATION_ORDER[next_idx]
    missed_day = days_since >= 2
    note = (
        f"Up next: Day {next_slot} — missed yesterday? No make-up sets."
        if missed_day
        else f"Day {next_slot} · Next up"
    )
    return {
        "slot": next_slot,
        "label": f"Day {next_slot}",
        "last_slot": assigned_last,
        "last_completed_date": last_day.isoformat(),
        "days_since_last": days_since,
        "missed_day": missed_day,
        "note": note,
    }


def estimate_exercise_minutes(ex: Exercise, sets: int) -> float:
    return ex.setup_min + (sets * ex.work_min_per_set) + (max(sets - 1, 0) * ex.rest_sec / 60.0)


def _experimental_score(ex: Exercise, readiness_level: str, goal: str, sore_regions: set[str]) -> float:
    g_val = 1.2 if (goal == "muscle_gain" and ex.is_compound) else 1.0
    m_val = 1.3 if ex.is_compound else 0.85
    p_val = 1.1 if ex.movement_pattern in {"horizontal_push", "horizontal_pull", "squat", "hinge"} else 0.9
    primaries = {m.lower() for m in json.loads(ex.primary_muscles_json or "[]")}
    c_val = 0.55 if (primaries & sore_regions) else 1.0
    t_val = estimate_exercise_minutes(ex, 3)
    f_val = 4.0 if ex.id in {"bb_squat", "bb_rdl", "bb_ohp"} else (2.5 if ex.is_compound else 1.0)
    lam = LAMBDA_BY_READINESS.get(readiness_level, 1.0)
    return (g_val * m_val * p_val * c_val) / max(t_val + lam * f_val, 0.1)


def _equipment_ok(ex: Exercise, gym_ok: bool, user_equipment: set[str]) -> bool:
    req = {e.lower() for e in json.loads(ex.equipment_json or "[]")}
    if not gym_ok and not ex.home_suitable:
        return False
    return bool(req & user_equipment) or ("bodyweight" in req)


def _estimate_rest_minutes(ex: Exercise, sets: int) -> float:
    return (max(sets - 1, 0) * ex.rest_sec) / 60.0


def _total_minutes(items: list[dict[str, Any]], use_superset: bool) -> float:
    if not items:
        return 0.0
    total = 0.0
    apply_discount = use_superset and len(items) >= 2
    for i in items:
        est = float(i["est_min"])
        if apply_discount and "rest_min" in i:
            rest = min(float(i["rest_min"]), est)
            total += (est - rest) + rest * (1.0 - SUPERSET_REST_SAVINGS)
        elif apply_discount:
            total += est * (1.0 - SUPERSET_REST_SAVINGS)
        else:
            total += est
    return round(total, 1)


def build_workout_session(
    db: Session,
    *,
    goal: str,
    experience_level: str,
    available_time_min: int,
    gym_ok: bool,
    equipment: list[str],
    readiness_level: str,
    sore_regions: set[str],
    pain_items: list[dict[str, Any]],
    recent_muscles: set[str] | None = None,
    preferred_exercises: set[str] | None = None,
) -> dict[str, Any]:
    """Deterministic compound-first workout builder with safety exclusion, R2/R3 adaptation, and R1 compression."""
    all_ex = list(db.scalars(select(Exercise).order_by(Exercise.id.asc())).all())
    excluded_tags, pain_regions = active_risk_exclusions(pain_items)
    unmapped_regions = unmapped_pain_regions(pain_items)
    user_eq = {e.lower() for e in equipment}
    if not gym_ok:
        user_eq.discard("gym_full")

    # Stage 1: R8 safety & R3 equipment hard filters
    safe_pool = [ex for ex in all_ex if is_exercise_safe(ex, excluded_tags)]
    excluded_by_pain = [ex.name for ex in all_ex if not is_exercise_safe(ex, excluded_tags)]

    # Light recovery session on RED readiness or unmapped pain region (NEVER fall through to compound workout)
    if readiness_level == "red" or unmapped_regions:
        mob = next((e for e in safe_pool if e.id == "mobility_flow"), None)
        pref_active_red = len({p for p in (preferred_exercises or set()) if p}) > 0
        removed_red = [e.name for e in all_ex if e.is_compound and _equipment_ok(e, gym_ok, user_eq)][:2]
        if mob is not None:
            est = max(5.0, min(float(max(available_time_min, 0)), 15.0)) if available_time_min > 0 else 15.0
            items_red = [
                {
                    "id": mob.id,
                    "name": mob.name,
                    "movement_pattern": mob.movement_pattern,
                    "equipment": json.loads(mob.equipment_json),
                    "primary_muscles": json.loads(mob.primary_muscles_json),
                    "secondary_muscles": json.loads(mob.secondary_muscles_json),
                    "sets": 2,
                    "reps": "5 min easy",
                    "rir": "N/A",
                    "is_compound": False,
                    "est_min": est,
                    "cues": mob.cues,
                    "direct_sets": 0.5,
                }
            ]
            vol_red: dict[str, float] = {"core": 0.5}
        else:
            est = 0.0
            items_red = []
            vol_red = {}
        return {
            "focus": "Rest / Active Recovery (Conservative)",
            "items": items_red,
            "estimated_min": round(est, 1),
            "superset_applied": False,
            "volume_accounting": vol_red,
            "excluded_by_pain": excluded_by_pain,
            "pain_regions": pain_regions,
            "unmapped_pain_regions": unmapped_regions,
            "time_overrun": est > available_time_min,
            "removed_for_recovery": removed_red,
            "preferred_active": pref_active_red,
            "override_items": [],
            "heuristic_note": "S(e) is an experimental engineering heuristic, not validated physiology.",
        }

    eligible = [ex for ex in safe_pool if ex.movement_pattern != "recovery" and _equipment_ok(ex, gym_ok, user_eq)]

    # Avoid heavy lower-body compound on sore legs under AMBER readiness
    removed_for_recovery: list[str] = []
    if readiness_level == "amber" and (sore_regions & {"legs", "quads", "hamstrings", "glutes", "calves"}):
        heavy_lower = [ex for ex in eligible if ex.id in {"bb_squat", "bb_rdl", "leg_press"}]
        for ex in heavy_lower:
            removed_for_recovery.append(ex.name)
        eligible = [ex for ex in eligible if ex.id not in {"bb_squat", "bb_rdl", "leg_press"}]

    # Deprioritize recently trained muscles (e.g. "நேத்து chest workout") without hard-blocking if nothing else fits
    rec_muscles = {m.lower() for m in (recent_muscles or set())}
    deprioritized = sore_regions | rec_muscles
    if "legs" in deprioritized:
        deprioritized |= {"quads", "hamstrings", "glutes", "calves"}
    pref_set = {p for p in (preferred_exercises or set()) if p}
    pref_active = len(pref_set) > 0

    # Deterministic selection by movement pattern (compound-first, honoring user preferences first)
    target_patterns = ["horizontal_push", "horizontal_pull", "squat", "hinge", "vertical_push", "core"]
    base_sets = 3 if readiness_level == "green" else 2
    if experience_level == "beginner":
        base_sets = min(base_sets, BEGINNER_MAX_SETS)

    selected: list[dict[str, Any]] = []
    override_items: list[dict[str, str]] = []
    for pat in target_patterns:
        cands = [ex for ex in eligible if ex.movement_pattern == pat]
        if not cands:
            continue

        is_override = False
        override_reason: str | None = None
        pool = cands
        if pref_active:
            pref_cands = [ex for ex in cands if ex.id in pref_set]
            if pref_cands:
                pool = pref_cands
            else:
                # Deterministic R11 override — explain EXACTLY why an unselected exercise appeared
                is_override = True
                pref_in_pat = [ex for ex in all_ex if ex.movement_pattern == pat and ex.id in pref_set]
                if any(not is_exercise_safe(ex, excluded_tags) for ex in pref_in_pat):
                    override_reason = (
                        "Your preferred exercise in this pattern was excluded by your pain flag (R8)."
                    )
                elif any(ex.name in removed_for_recovery for ex in pref_in_pat):
                    override_reason = (
                        "Your preferred exercise in this pattern was removed for AMBER lower-body recovery (R2)."
                    )
                elif pref_in_pat:
                    override_reason = (
                        "No preferred exercise fits your current equipment/gym setting (R3)."
                    )
                else:
                    override_reason = (
                        "No preferred exercise selected for this pattern — added for balanced training."
                    )

        pool.sort(
            key=lambda e: (-_experimental_score(e, readiness_level, goal, deprioritized), e.id)
        )
        pick = pool[0]
        sets = base_sets if pick.is_compound else max(2, base_sets - 1)
        est = estimate_exercise_minutes(pick, sets)
        rest_min = _estimate_rest_minutes(pick, sets)
        if is_override and override_reason:
            override_items.append({"id": pick.id, "name": pick.name, "reason": override_reason})
        selected.append(
            {
                "id": pick.id,
                "name": pick.name,
                "movement_pattern": pick.movement_pattern,
                "equipment": json.loads(pick.equipment_json),
                "primary_muscles": json.loads(pick.primary_muscles_json),
                "secondary_muscles": json.loads(pick.secondary_muscles_json),
                "sets": sets,
                "reps": "8-12" if pick.is_compound else "12-15",
                "rir": "2-3",
                "is_compound": pick.is_compound,
                "est_min": round(est, 1),
                "rest_min": round(rest_min, 2),
                "cues": pick.cues,
                "direct_sets": float(sets),
                "is_override": is_override,
                "override_reason": override_reason,
                "_ex": pick,
            }
        )

    # Stage 3: R1 time compression
    use_superset = available_time_min <= SUPERSET_TRIGGER_MIN
    while _total_minutes(selected, use_superset) > available_time_min and len(selected) > 0:
        # 1. Trim accessories to floor 2
        acc_trim = next((i for i in reversed(selected) if not i["is_compound"] and i["sets"] > 2), None)
        if acc_trim:
            acc_trim["sets"] -= 1
            acc_trim["direct_sets"] = float(acc_trim["sets"])
            acc_trim["est_min"] = round(estimate_exercise_minutes(acc_trim["_ex"], acc_trim["sets"]), 1)
            acc_trim["rest_min"] = round(_estimate_rest_minutes(acc_trim["_ex"], acc_trim["sets"]), 2)
            continue
        # 2. Drop lowest-priority accessory
        acc_drop = next((idx for idx in range(len(selected) - 1, -1, -1) if not selected[idx]["is_compound"]), None)
        if acc_drop is not None:
            selected.pop(acc_drop)
            continue
        # 3. Trim compounds to floor 2
        comp_trim = next((i for i in reversed(selected) if i["sets"] > 2), None)
        if comp_trim:
            comp_trim["sets"] -= 1
            comp_trim["direct_sets"] = float(comp_trim["sets"])
            comp_trim["est_min"] = round(estimate_exercise_minutes(comp_trim["_ex"], comp_trim["sets"]), 1)
            comp_trim["rest_min"] = round(_estimate_rest_minutes(comp_trim["_ex"], comp_trim["sets"]), 2)
            continue
        # 4. Drop last compound as final fallback if still over budget
        if len(selected) > 1:
            selected.pop()
            continue
        break

    for item in selected:
        ex_obj: Exercise = item.pop("_ex")
        subs = sorted(
            [
                {
                    "id": alt.id,
                    "name": alt.name,
                    "movement_pattern": alt.movement_pattern,
                    "equipment": json.loads(alt.equipment_json),
                    "primary_muscles": json.loads(alt.primary_muscles_json),
                    "secondary_muscles": json.loads(alt.secondary_muscles_json),
                    "is_compound": alt.is_compound,
                    "home_suitable": alt.home_suitable,
                    "cues": alt.cues,
                }
                for alt in safe_pool
                if alt.substitution_group == ex_obj.substitution_group
                and alt.id != ex_obj.id
                and alt.movement_pattern != "recovery"
                and _equipment_ok(alt, gym_ok, user_eq)
            ],
            key=lambda a: a["id"],
        )
        item["substitutes"] = subs[:3]

    est_total = _total_minutes(selected, use_superset)
    # Never lie by clamping duration — est_total reflects actual computed session time

    # Calculate direct + indirect volume summary
    volume: dict[str, float] = {}
    for item in selected:
        for m in item["primary_muscles"]:
            volume[m] = round(volume.get(m, 0.0) + item["sets"], 1)
        for m in item["secondary_muscles"]:
            volume[m] = round(volume.get(m, 0.0) + item["sets"] * 0.5, 1)

    focus = "Upper / Full-Body Recovery" if readiness_level == "amber" else "Full-Body Compound"
    # Keep only overrides that survived R1 time compression
    selected_ids = {i["id"] for i in selected}
    final_overrides = [o for o in override_items if o["id"] in selected_ids]
    return {
        "focus": focus,
        "items": selected,
        "estimated_min": round(est_total, 1),
        "time_overrun": est_total > available_time_min,
        "superset_applied": use_superset and len(selected) >= 2,
        "volume_accounting": volume,
        "excluded_by_pain": excluded_by_pain,
        "pain_regions": pain_regions,
        "unmapped_pain_regions": unmapped_regions,
        "removed_for_recovery": removed_for_recovery,
        "preferred_active": pref_active,
        "override_items": final_overrides,
        "heuristic_note": "S(e) is an experimental engineering heuristic, not validated physiology.",
    }
