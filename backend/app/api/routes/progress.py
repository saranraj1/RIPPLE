from __future__ import annotations

from app.api.routes.common import *  # noqa: F401,F403
from app.api.routes.common import (  # noqa: F401
    _DUMMY_SCRYPT_HASH,
    _build_session_payload,
    _check_rate_limit,
    _client_ip,
    _hash_password,
    _persist_new_plan,
    _read_upload_bounded,
    _require_consent,
    _require_user,
    _sanitize_upload_filename,
    _sign_session_token,
    _user_price_override_map,
    _utc_today_iso,
    _validate_iso_date,
    _verify_password,
    _verify_session_token,
)

router = APIRouter()

@router.get("/progress/week")
def get_progress_week(
    request: Request,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    _check_rate_limit("progress_week", f"{user.id}:{_client_ip(request)}", max_requests=60, window_seconds=60.0)
    nutr = assess_nutrition_window(db, user.id, days=7)
    sets_logged = int(
        db.scalar(
            select(func.count(Event.id)).where(
                Event.user_id == user.id,
                Event.event_type == "workout_logged",
            )
        )
        or 0
    )
    plans_count = int(
        db.scalar(select(func.count(Plan.id)).where(Plan.user_id == user.id)) or 0
    )
    fb_rows = db.execute(
        select(RecommendationFeedback.action, func.count(RecommendationFeedback.id))
        .where(RecommendationFeedback.user_id == user.id)
        .group_by(RecommendationFeedback.action)
    ).all()
    fb_counts = {action: int(cnt) for action, cnt in fb_rows}
    accepted = fb_counts.get("accept", 0)
    rejected = fb_counts.get("reject", 0)
    total_fb = sum(fb_counts.values())

    daily_protein_per_inr: list[dict[str, Any]] = []
    for ds in nutr["day_completeness"]:
        calc = calculate_day_nutrition(db, user.id, ds["date"])
        p_val = calc["nutrients"].get("protein_g", {}).get("lower_bound")
        cost = float(calc.get("approx_cost_inr") or 0.0)
        ratio = round(float(p_val) / cost, 2) if (p_val is not None and cost > 0) else None
        daily_protein_per_inr.append(
            {
                "date": ds["date"],
                "label": ds["label"],
                "protein_g": p_val,
                "cost_inr": round(cost, 1),
                "g_per_inr": ratio,
            }
        )

    return {
        "complete_food_days": nutr["complete_days"],
        "window_days": nutr["days"],
        "sets_logged": sets_logged,
        "plans_generated": plans_count,
        "feedback_summary": {"accept": accepted, "reject": rejected, "total": total_fb},
        "day_completeness": nutr["day_completeness"],
        "daily_protein_per_inr": daily_protein_per_inr,
    }




@router.post("/progress/recap")
async def progress_weekly_recap(
    body: ProgressRecapRequest,
    request: Request,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Generate a grounded 2-sentence weekly recap via Sarvam Token Factory (+ optional translation)."""
    def _load_recap_stats() -> tuple[Any, Any, dict[str, Any]]:
        u, prof = _require_user(db, x_user_id, authorization, ripple_session)
        nutr = assess_nutrition_window(db, u.id, days=7)
        sets_logged = int(
            db.scalar(
                select(func.count(Event.id)).where(
                    Event.user_id == u.id,
                    Event.event_type == "workout_logged",
                )
            )
            or 0
        )
        plans_count = int(db.scalar(select(func.count(Plan.id)).where(Plan.user_id == u.id)) or 0)
        fb_rows = db.execute(
            select(RecommendationFeedback.action, func.count(RecommendationFeedback.id))
            .where(RecommendationFeedback.user_id == u.id)
            .group_by(RecommendationFeedback.action)
        ).all()
        fb_counts = {action: int(cnt) for action, cnt in fb_rows}
        return u, prof, {
            "complete_food_days": nutr["complete_days"],
            "window_days": nutr["days"],
            "sets_logged": sets_logged,
            "plans_generated": plans_count,
            "feedback_accept": fb_counts.get("accept", 0),
            "feedback_reject": fb_counts.get("reject", 0),
        }

    user, profile, stats = await run_in_threadpool(_load_recap_stats)
    _check_rate_limit("progress_recap", f"{user.id}:{_client_ip(request)}", max_requests=20, window_seconds=60.0)
    lang = normalize_language_code(body.language_code or profile.preferred_language)
    if settings.sarvam_mode() != "live" or not profile.consent_sarvam_at:
        return {
            "recap": deterministic_weekly_recap(stats),
            "model": "deterministic",
            "source": "deterministic_fallback",
            "language_code": lang,
            "translated": False,
            "latency_ms": 0.0,
            "stats": stats,
        }
    try:
        res = await generate_weekly_recap(stats)
    except (SarvamError, RuntimeError):
        res = {
            "recap": deterministic_weekly_recap(stats),
            "model": "deterministic",
            "source": "deterministic_fallback",
            "latency_ms": 0.0,
        }
    recap_text = res["recap"]
    was_translated = False
    if lang != "en-IN":
        try:
            recap_text, was_translated = await translate_text(
                recap_text, source_language_code="en-IN", target_language_code=lang
            )
        except (SarvamError, RuntimeError):
            was_translated = False
    res["recap"] = recap_text
    res["language_code"] = lang
    res["translated"] = was_translated
    res["stats"] = stats
    return res


def _build_memory_payload(db: Session, user_id: str) -> dict[str, Any]:
    profile = db.get(Profile, user_id)
    standing = json.loads(profile.standing_constraints_json or "{}") if profile else {}
    allergens = json.loads(profile.allergens_json or "[]") if profile else []

    stated_defaults: list[dict[str, Any]] = []
    if "time_min" in standing:
        stated_defaults.append(
            {"key": "time_min", "label": f"Workout default: {int(standing['time_min'])} min"}
        )
    if "dinner_budget_inr" in standing:
        stated_defaults.append(
            {"key": "dinner_budget_inr", "label": f"Dinner budget default: ₹{int(round(float(standing['dinner_budget_inr'])))}"}
        )
    if "gym_ok" in standing:
        stated_defaults.append(
            {"key": "gym_ok", "label": "Gym access: open" if bool(standing["gym_ok"]) else "Gym access: home workouts"}
        )

    preferred_ids: list[str] = list(standing.get("preferred_exercises") or [])
    dismissed: list[str] = list(standing.get("dismissed_promotions") or [])
    promotions = detect_standing_promotions(db, user_id)

    fb_rows = db.scalars(
        select(RecommendationFeedback)
        .where(RecommendationFeedback.user_id == user_id)
        .order_by(RecommendationFeedback.created_at.desc())
        .limit(100)
    ).all()
    counts = {
        "workout_accept": 0,
        "workout_reject": 0,
        "meal_accept": 0,
        "meal_reject": 0,
        "exercise_swap": 0,
    }
    for r in fb_rows:
        if r.target_type == "exercise_swap":
            counts["exercise_swap"] += 1
        elif r.target_type == "meal":
            if r.action == "accept":
                counts["meal_accept"] += 1
            elif r.action == "reject":
                counts["meal_reject"] += 1
        elif r.target_type == "workout":
            if r.action == "accept":
                counts["workout_accept"] += 1
            elif r.action == "reject":
                counts["workout_reject"] += 1

    # Summarize repeated feedback targets (>=2 signals)
    target_tally: dict[tuple[str, str, str], int] = {}
    for r in fb_rows:
        key = (r.target_type, r.target_id, r.action)
        target_tally[key] = target_tally.get(key, 0) + 1
    repeated_feedback = [
        {"target_type": tt, "target_id": tid, "action": act, "count": cnt}
        for (tt, tid, act), cnt in sorted(target_tally.items(), key=lambda x: -x[1])
        if cnt >= 2
    ][:6]

    return {
        "stated": {
            "goal": profile.goal if profile else "muscle_gain",
            "diet_type": profile.diet_type if profile else "eggetarian",
            "allergens": allergens,
            "preferred_language": profile.preferred_language if profile else "ta-IN",
            "defaults": stated_defaults,
            "preferred_exercises": preferred_ids,
        },
        "inferred": {
            "promotions": promotions,
            "dismissed_promotions": dismissed,
            "repeated_feedback": repeated_feedback,
        },
        "feedback_counts": counts,
    }


@router.get("/memory")
def get_adaptive_memory(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    return _build_memory_payload(db, user.id)


@router.post("/memory/preference/clear")
def clear_memory_preference(
    body: MemoryClearRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, profile = _require_user(db, x_user_id, authorization, ripple_session)
    standing = json.loads(profile.standing_constraints_json or "{}")

    if body.kind == "standing_default":
        if body.key in {"time_min", "dinner_budget_inr", "gym_ok"}:
            standing.pop(body.key, None)
    elif body.kind == "dismissed_promotion":
        dismissed = list(standing.get("dismissed_promotions") or [])
        standing["dismissed_promotions"] = [k for k in dismissed if k != body.key]
    elif body.kind == "preferred_exercise":
        prefs = list(standing.get("preferred_exercises") or [])
        standing["preferred_exercises"] = [x for x in prefs if x != body.key]

    profile.standing_constraints_json = json.dumps(standing)
    db.flush()
    plan_bundle = _persist_new_plan(db, user.id)
    return {
        "memory": _build_memory_payload(db, user.id),
        "plan_bundle": plan_bundle,
    }


@router.post("/demo/seed-5d")
def seed_five_day_sample_log(
    request: Request,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Explicitly seed 5 clearly labeled synthetic complete days for hackathon demos.

    Populates realistic South Indian hostel meals (deliberately low iron & calcium
    to demonstrate Nutrient Gap Rescue honestly), 3 repeated '₹60 dinner' constraints
    (to trigger Adaptive Memory promotion), and sample workout sets.
    """
    if not settings.enable_demo:
        raise HTTPException(
            status_code=403,
            detail="Demo seeding is disabled in this environment.",
        )
    from datetime import timedelta

    from app.context.events import IST, to_local_date

    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    _check_rate_limit("demo_seed_5d", f"{user.id}:{_client_ip(request)}", max_requests=10, window_seconds=60.0)
    today = to_local_date(datetime.now(IST))

    sample_meals = [
        {"food_id": "idli", "qty": 3, "unit": "piece", "slot": "breakfast"},
        {"food_id": "cooked_rice", "qty": 2, "unit": "cup", "slot": "lunch"},
        {"food_id": "sambar", "qty": 1, "unit": "bowl", "slot": "lunch"},
        {"food_id": "dosa", "qty": 2, "unit": "piece", "slot": "dinner"},
    ]
    valid_food_ids = {f.id for f in db.scalars(select(Food)).all()}
    filtered_meals = [m for m in sample_meals if m["food_id"] in valid_food_ids]
    if not filtered_meals:
        first_foods = db.scalars(select(Food).limit(3)).all()
        filtered_meals = [
            {"food_id": f.id, "qty": 1, "unit": f.serving_unit, "slot": "lunch"} for f in first_foods
        ]

    days_seeded = 0
    for offset in range(1, 6):
        d = today - timedelta(days=offset)
        d_str = d.isoformat()
        ev_time = datetime(d.year, d.month, d.day, 13, 0, tzinfo=IST).astimezone(timezone.utc).isoformat()

        # Idempotent guard: skip if synthetic seed already logged for this day
        existing_day_ev = db.scalars(
            select(Event).where(
                Event.user_id == user.id,
                Event.event_type == "meal_logged",
                Event.provenance == "synthetic_demo",
                Event.occurred_at == ev_time,
            )
        ).first()
        if existing_day_ev is None:
            append_event(
                db,
                user_id=user.id,
                event_type="meal_logged",
                payload={"items": filtered_meals, "note": "Synthetic 5-day demo log"},
                provenance="synthetic_demo",
                occurred_at=ev_time,
            )
            days_seeded += 1

        ds = db.get(DayStatus, (user.id, d_str))
        if ds is None:
            db.add(DayStatus(user_id=user.id, date=d_str, is_complete=True, marked_by="demo"))
        else:
            ds.is_complete = True
            ds.marked_by = "demo"

        # Seed 3 repeated temporary ₹60 dinner constraints across distinct days (triggers Adaptive Memory!)
        if offset <= 3:
            c_time = datetime(d.year, d.month, d.day, 17, 30, tzinfo=IST).astimezone(timezone.utc).isoformat()
            existing_c = db.scalars(
                select(Event).where(
                    Event.user_id == user.id,
                    Event.event_type == "constraint_set",
                    Event.provenance == "synthetic_demo",
                    Event.occurred_at == c_time,
                )
            ).first()
            if existing_c is None:
                append_event(
                    db,
                    user_id=user.id,
                    event_type="constraint_set",
                    payload={"type": "budget_inr", "value": 60, "scope": "today", "applies_to": "dinner"},
                    provenance="synthetic_demo",
                    occurred_at=c_time,
                )

    db.commit()
    plan_bundle = _persist_new_plan(db, user.id)
    return {
        "seeded_days": 5,
        "new_meal_days": days_seeded,
        "note": "Loaded 5 synthetic complete days (labeled demo data) to unlock Gap Rescue & Adaptive Memory.",
        "memory": _build_memory_payload(db, user.id),
        "plan_bundle": plan_bundle,
    }


