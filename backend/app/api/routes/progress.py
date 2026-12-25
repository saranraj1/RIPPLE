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
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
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
    return {
        "complete_food_days": nutr["complete_days"],
        "window_days": nutr["days"],
        "sets_logged": sets_logged,
        "plans_generated": plans_count,
        "feedback_summary": {"accept": accepted, "reject": rejected, "total": total_fb},
        "day_completeness": nutr["day_completeness"],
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


