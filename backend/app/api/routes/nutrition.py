from __future__ import annotations

from app.api.routes.common import *  # noqa: F401,F403
from app.api.routes.common import (  # noqa: F401
    _DUMMY_SCRYPT_HASH,
    _build_session_payload,
    _check_rate_limit,
    _client_ip,
    _extract_session_token,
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

@router.get("/foods/search")
def foods_search(
    request: Request,
    q: str = Query(default="", max_length=120),
    limit: int = Query(default=12, ge=1, le=50),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _check_rate_limit("foods_search", _client_ip(request), max_requests=60, window_seconds=60.0)
    total = int(db.scalar(select(func.count(Food.id))) or 0)
    items = search_foods(db, q, limit=limit)
    uid: str | None = None
    token = _extract_session_token(authorization, ripple_session)
    if token is not None:
        uid = _verify_session_token(token)
        if uid is None:
            raise HTTPException(status_code=401, detail="Invalid session token.")
    elif not settings.is_production:
        requested = (x_user_id or DEMO_USER_ID).strip()
        if requested == DEMO_USER_ID:
            uid = DEMO_USER_ID
    if uid:
        overrides = _user_price_override_map(db, uid)
        if overrides:
            for item in items:
                fid = item.get("food_id") or item.get("id")
                if fid in overrides:
                    item["approx_price_inr"] = overrides[fid]
                    item["price_source"] = "user_override"
    return {"query": q, "total": total, "items": items}


@router.patch("/foods/{food_id}/price")
def update_food_price(
    food_id: str,
    body: FoodPriceUpdateRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    food = db.get(Food, food_id)
    if food is None:
        raise HTTPException(status_code=404, detail=f"Food not found: {food_id}")
    new_price = round(float(body.approx_price_inr), 1)
    override = db.scalar(
        select(UserFoodPriceOverride).where(
            UserFoodPriceOverride.user_id == user.id,
            UserFoodPriceOverride.food_id == food_id,
        )
    )
    if override is None:
        override = UserFoodPriceOverride(
            user_id=user.id,
            food_id=food_id,
            approx_price_inr=new_price,
            updated_at=datetime.now(timezone.utc),
        )
        try:
            db.add(override)
            db.flush()
        except IntegrityError:
            db.rollback()
            override = db.scalar(
                select(UserFoodPriceOverride).where(
                    UserFoodPriceOverride.user_id == user.id,
                    UserFoodPriceOverride.food_id == food_id,
                )
            )
            if override is None:
                raise
            override.approx_price_inr = new_price
            override.updated_at = datetime.now(timezone.utc)
            db.flush()
    else:
        override.approx_price_inr = new_price
        override.updated_at = datetime.now(timezone.utc)
        db.flush()
    plan_bundle = _persist_new_plan(db, user.id)
    return {
        "food_id": food.id,
        "name": food.name,
        "approx_price_inr": override.approx_price_inr,
        "price_source": "user_override",
        "plan_bundle": plan_bundle,
    }


@router.post("/meals")
def log_meal(
    body: MealLogRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    target_date = _validate_iso_date(body.date) if body.date else to_local_date(datetime.now(timezone.utc)).isoformat()
    resolved_items: list[dict[str, Any]] = []
    for item in body.items:
        food = db.get(Food, item.food_id)
        if food is None:
            raise HTTPException(status_code=404, detail=f"Food not found: {item.food_id}")
        resolved_items.append(
            {
                "name_as_said": food.name.lower(),
                "food_id": food.id,
                "food_name": food.name,
                "qty": item.qty,
                "unit": item.unit or food.serving_unit,
                "slot": body.slot,
                "status": "resolved",
            }
        )
    ev = append_event(
        db,
        user_id=user.id,
        event_type="meal_logged",
        payload={"slot": body.slot, "items": resolved_items},
        provenance="user_stated",
        occurred_at=f"{target_date}T12:00:00+00:00",
    )
    db.commit()
    return {"event_id": ev.id, "nutrition_day": calculate_day_nutrition(db, user.id, target_date)}


@router.post("/meals/copy-previous")
def copy_previous_day_meals(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Duplicate real logged meals from the most recent prior day (< today) within 7 days."""
    from app.context.events import to_local_date

    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    today_date = to_local_date(datetime.now(timezone.utc))
    today_iso = today_date.isoformat()
    valid_food_ids = {f.id: f for f in db.scalars(select(Food)).all()}

    events = db.scalars(
        select(Event)
        .where(Event.user_id == user.id, Event.event_type == "meal_logged")
        .order_by(Event.occurred_at.desc())
    ).all()

    by_date: dict[str, list[dict[str, Any]]] = {}
    for ev in events:
        try:
            ev_date = to_local_date(ev.occurred_at)
        except ValueError:
            continue
        if ev_date >= today_date or (today_date - ev_date).days > 7:
            continue
        payload = json.loads(ev.payload_json or "{}")
        items = payload.get("items") or []
        for item in items:
            fid = item.get("food_id")
            if fid and fid in valid_food_ids:
                food = valid_food_ids[fid]
                by_date.setdefault(ev_date.isoformat(), []).append(
                    {
                        "name_as_said": food.name.lower(),
                        "food_id": food.id,
                        "food_name": food.name,
                        "qty": float(item.get("qty") or 1.0),
                        "unit": item.get("unit") or food.serving_unit,
                        "slot": item.get("slot") or payload.get("slot") or "lunch",
                        "status": "resolved",
                    }
                )

    if not by_date:
        raise HTTPException(
            status_code=404,
            detail="No prior meal logs found in the last 7 days to copy.",
        )

    source_date = max(by_date.keys())
    items_to_copy = by_date[source_date]
    append_event(
        db,
        user_id=user.id,
        event_type="meal_logged",
        payload={"slot": "day_copy", "items": items_to_copy, "copied_from": source_date},
        provenance="user_stated",
        occurred_at=f"{today_iso}T12:00:00+00:00",
    )
    db.commit()
    return {
        "copied_from": source_date,
        "item_count": len(items_to_copy),
        "nutrition_day": calculate_day_nutrition(db, user.id, today_iso),
    }


@router.post("/day/complete")
def mark_day_complete(
    body: DayCompleteRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    norm_date = _validate_iso_date(body.date)
    ds = db.get(DayStatus, (user.id, norm_date))
    if ds is None:
        ds = DayStatus(user_id=user.id, date=norm_date, is_complete=body.is_complete, marked_by="user")
        try:
            db.add(ds)
            db.commit()
        except IntegrityError:
            db.rollback()
            ds = db.get(DayStatus, (user.id, norm_date))
            if ds is None:
                raise
            ds.is_complete = body.is_complete
            ds.marked_by = "user"
            db.commit()
    else:
        ds.is_complete = body.is_complete
        ds.marked_by = "user"
        db.commit()
    return {"date": norm_date, "is_complete": body.is_complete}


@router.get("/nutrition/day")
def get_nutrition_day(
    target_date: str | None = Query(default=None, alias="date"),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    d_str = _validate_iso_date(target_date) if target_date else to_local_date(datetime.now(timezone.utc)).isoformat()
    return calculate_day_nutrition(db, user.id, d_str)


@router.get("/nutrition/assessment")
def get_nutrition_assessment(
    days: int = Query(default=7, ge=1, le=30),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    return assess_nutrition_window(db, user.id, days=days)


@router.get("/nutrition/gap-rescue")
def get_nutrition_gap_rescue(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    from app.nutrition.gap_rescue import build_gap_rescue

    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    return build_gap_rescue(db, user.id)


@router.get("/nutrition/energy")
def get_nutrition_energy(
    target_date: str | None = Query(default=None, alias="date"),
    activity: str = Query(default="moderate", max_length=32),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    from app.nutrition.energy import calculate_energy_metrics

    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    d_str = _validate_iso_date(target_date) if target_date else to_local_date(datetime.now(timezone.utc)).isoformat()
    return calculate_energy_metrics(db, user.id, d_str, activity=activity)


@router.patch("/nutrition/body-metrics")
def update_body_metrics(
    body: BodyMetricsUpdateRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    from app.nutrition.energy import calculate_energy_metrics

    user, profile = _require_user(db, x_user_id, authorization, ripple_session)
    profile.age = body.age
    profile.height_cm = round(float(body.height_cm), 1)
    profile.weight_kg = round(float(body.weight_kg), 1)
    if body.goal is not None:
        profile.goal = body.goal
    db.commit()
    _persist_new_plan(db, user.id)
    return calculate_energy_metrics(db, user.id, to_local_date(datetime.now(timezone.utc)).isoformat())


class AskAgentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=3, max_length=800)


from app.nutrition.pantry import PantryRecipeRequest, build_pantry_recipe


@router.post("/nutrition/pantry-recipe")
async def create_pantry_recipe(
    body: PantryRecipeRequest,
    request: Request,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Build a shelf-ingredient hostel recipe with deterministic macro totals (NULL != 0)."""
    user, profile = await run_in_threadpool(_require_user, db, x_user_id, authorization, ripple_session)
    _check_rate_limit("pantry_recipe", f"{user.id}:{_client_ip(request)}", max_requests=20, window_seconds=60.0)
    return await build_pantry_recipe(db, user, profile, body)


@router.post("/nutrition/ask-agent")
async def ask_nutrition_agent(
    body: AskAgentRequest,
    request: Request,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Read-only advisory Q&A via Sarvam Managed Agents (ripple-nutrition-safety).

    Strictly never mutates DB, meal logs, events, or plans.
    """
    from app.sarvam.managed_agent import ask_managed_agent

    user, profile = await run_in_threadpool(_require_user, db, x_user_id, authorization, ripple_session)
    _check_rate_limit("ask_agent", f"{user.id}:{_client_ip(request)}", max_requests=10, window_seconds=60.0)
    _require_consent(profile)

    if settings.managed_agent_mode() != "live":
        return {
            "ok": False,
            "mode": "degraded_manual",
            "agent_id": None,
            "conversation_id": None,
            "reply": None,
            "latency_ms": 0,
            "read_only": True,
            "error": "Managed Agent is not configured in this environment.",
        }

    allergens = profile.allergens_json or "[]"
    standing = json.loads(profile.standing_constraints_json or "{}")
    daily_budget = standing.get("daily_budget_inr")
    if daily_budget is None and standing.get("dinner_budget_inr") is not None:
        daily_budget = standing.get("dinner_budget_inr")
    if daily_budget is None:
        daily_budget = 180
    context_summary = (
        f"User profile context (read-only): diet_type={profile.diet_type}, "
        f"goal={profile.goal}, allergens={allergens}, default_daily_budget_inr={daily_budget}."
    )
    try:
        return await ask_managed_agent(
            body.question,
            context_summary=context_summary,
            end_user_id=user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SarvamQuotaError as exc:
        raise HTTPException(status_code=402, detail={"message": str(exc), "fallback": "manual"}) from exc
    except SarvamAuthError as exc:
        raise HTTPException(
            status_code=503,
            detail={"message": "Managed Agent authentication is misconfigured.", "fallback": "manual"},
        ) from exc
    except (SarvamRateLimitError, SarvamUnavailableError) as exc:
        raise HTTPException(status_code=503, detail={"message": str(exc), "fallback": "manual"}) from exc


# --- Day 3: Exercise, Readiness & Ripple Planner Routes ---

