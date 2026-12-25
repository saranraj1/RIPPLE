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
    q: str = Query(default="", max_length=120),
    limit: int = Query(default=12, ge=1, le=50),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    total = int(db.scalar(select(func.count(Food.id))) or 0)
    items = search_foods(db, q, limit=limit)
    uid: str | None = None
    token = _extract_session_token(authorization, ripple_session)
    if token is not None:
        uid = _verify_session_token(token)
        if uid is None:
            raise HTTPException(status_code=401, detail="Invalid session token.")
    elif not settings.is_production:
        uid = (x_user_id or DEMO_USER_ID).strip()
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
    target_date = _validate_iso_date(body.date) if body.date else _utc_today_iso()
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
    d_str = _validate_iso_date(target_date) if target_date else _utc_today_iso()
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


# --- Day 3: Exercise, Readiness & Ripple Planner Routes ---

