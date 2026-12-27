from __future__ import annotations

import logging

from app.api.routes.common import *  # noqa: F401,F403

logger = logging.getLogger(__name__)
from app.sarvam.voice_agent import (
    extract_transcript_from_webhook,
    get_voice_agent_status,
    list_recent_interactions,
    verify_webhook_signature,
)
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

@router.post("/voice/transcribe")
async def voice_transcribe(
    request: Request,
    file: UploadFile = File(...),
    language_code: str = Form(default="unknown"),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, profile = await run_in_threadpool(_require_user, db, x_user_id, authorization, ripple_session)
    _check_rate_limit("voice_transcribe", f"{user.id}:{_client_ip(request)}", max_requests=30, window_seconds=60.0)
    _require_consent(profile)

    content_type = (file.content_type or "audio/webm").split(";")[0].strip().lower()
    if content_type not in ALLOWED_AUDIO_MIME_TYPES:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported audio MIME type: {content_type}",
        )
    filename = _sanitize_upload_filename(file.filename)
    audio_bytes = await _read_upload_bounded(file, settings.max_audio_bytes)
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Audio file is empty.")

    raw_lang = (language_code or "unknown").strip()
    normalized_lang = "unknown" if raw_lang.lower() in {"", "unknown", "auto"} else normalize_language_code(raw_lang)

    try:
        return await transcribe_audio(
            audio_bytes,
            filename=filename,
            content_type=content_type,
            language_code=normalized_lang,
        )
    except SarvamQuotaError as exc:
        logger.warning("voice_transcribe upstream error: %s", type(exc).__name__)
        raise HTTPException(status_code=402, detail="Speech transcription quota exhausted.") from exc
    except SarvamAuthError as exc:
        raise HTTPException(status_code=503, detail="Sarvam AI authentication is misconfigured.") from exc
    except SarvamRequestError as exc:
        msg = str(exc)
        logger.warning("voice_transcribe upstream error: %s", type(exc).__name__)
        if msg.startswith(("No clear speech detected", "Audio payload", "Unsupported audio")):
            raise HTTPException(status_code=400, detail=msg) from exc
        raise HTTPException(status_code=400, detail="Invalid speech transcription request.") from exc
    except (SarvamRateLimitError, SarvamUnavailableError) as exc:
        logger.warning("voice_transcribe upstream error: %s", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Speech transcription is temporarily unavailable.") from exc


@router.post("/interpret")
async def interpret_text(
    body: InterpretRequest,
    request: Request,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, profile = await run_in_threadpool(_require_user, db, x_user_id, authorization, ripple_session)
    _check_rate_limit("interpret", f"{user.id}:{_client_ip(request)}", max_requests=30, window_seconds=60.0)
    _require_consent(profile)

    text = body.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Input text cannot be empty.")

    try:
        result = await extract_proposal(text)
    except SarvamQuotaError as exc:
        logger.warning("interpret_text upstream error: %s", type(exc).__name__)
        raise HTTPException(
            status_code=402,
            detail={"message": "Sarvam AI quota exhausted.", "fallback": "manual"},
        ) from exc
    except SarvamAuthError as exc:
        raise HTTPException(
            status_code=503,
            detail={"message": "Sarvam AI authentication is misconfigured.", "fallback": "manual"},
        ) from exc
    except (SarvamRateLimitError, SarvamUnavailableError, SarvamRequestError) as exc:
        logger.warning("interpret_text upstream error: %s", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail={"message": "Interpretation service is temporarily unavailable.", "fallback": "manual"},
        ) from exc

    interp_id = f"int_{uuid.uuid4().hex[:16]}"
    if not result["ok"]:
        row = Interpretation(
            id=interp_id,
            user_id=user.id,
            raw_text=text,
            proposal_json="{}",
            resolved_json="{}",
            status="failed",
            latency_ms=result["latency_ms"],
            created_at=utc_now_iso(),
        )
        def _save_failed_interp() -> None:
            db.add(row)
            db.commit()

        await run_in_threadpool(_save_failed_interp)
        return {
            "interpretation_id": interp_id,
            "status": "failed",
            "fallback": "manual",
            "error": result["error"],
            "raw_text": text,
            "latency_ms": result["latency_ms"],
        }

    proposal: RippleExtractionProposal = result["proposal"]
    proposal_dict = proposal.model_dump()
    resolved_meals = await resolve_meal_items(db, proposal_dict.get("meal_items", []))
    row = Interpretation(
        id=interp_id,
        user_id=user.id,
        raw_text=text,
        proposal_json=json.dumps(proposal_dict, ensure_ascii=False),
        resolved_json=json.dumps({"meal_items": resolved_meals}, ensure_ascii=False),
        status="pending",
        latency_ms=result["latency_ms"],
        created_at=utc_now_iso(),
    )

    def _save_pending_interp() -> None:
        db.add(row)
        db.commit()

    await run_in_threadpool(_save_pending_interp)

    return {
        "interpretation_id": interp_id,
        "status": "pending",
        "raw_text": text,
        "proposal": proposal_dict,
        "resolved_meals": resolved_meals,
        "needs_clarification": proposal.needs_clarification,
        "latency_ms": result["latency_ms"],
        "attempts": result["attempts"],
    }


@router.post("/interpret/{interpretation_id}/confirm")
def confirm_interpretation(
    interpretation_id: str,
    body: ConfirmRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    upd = db.execute(
        update(Interpretation)
        .where(
            Interpretation.id == interpretation_id,
            Interpretation.user_id == user.id,
            Interpretation.status == "pending",
        )
        .values(status="confirmed")
    )
    if upd.rowcount == 0:
        interp = db.get(Interpretation, interpretation_id)
        if interp is None or interp.user_id != user.id:
            raise HTTPException(status_code=404, detail="Interpretation not found.")
        if interp.status == "confirmed":
            raise HTTPException(status_code=409, detail="Interpretation already confirmed.")
        if interp.status == "failed":
            raise HTTPException(status_code=400, detail="Cannot confirm a failed interpretation.")
        raise HTTPException(status_code=409, detail=f"Interpretation cannot be confirmed in status '{interp.status}'.")

    interp = db.get(Interpretation, interpretation_id, populate_existing=True)
    if interp is None:
        raise HTTPException(status_code=404, detail="Interpretation not found.")

    p = body.edited_proposal
    created_ids: list[str] = []

    nl = body.nutrition_label
    if nl is None and not p.meal_items:
        try:
            stored_resolved_obj = json.loads(interp.resolved_json or "{}")
        except (TypeError, ValueError):
            stored_resolved_obj = {}
        stored_nl = (
            stored_resolved_obj.get("nutrition_label")
            if isinstance(stored_resolved_obj, dict)
            else None
        )
        if stored_nl is not None:
            try:
                nl = NutritionLabelProposal.model_validate(stored_nl)
            except Exception as exc:
                db.rollback()
                raise HTTPException(
                    status_code=422,
                    detail="Stored nutrition_label payload is invalid.",
                ) from exc

    if nl is not None and nl.kind == "nutrition_label":
        custom_nutrients = {
            "kcal": nl.kcal,
            "protein_g": nl.protein_g,
            "carbs_g": nl.carbs_g,
            "fat_g": nl.fat_g,
            "fiber_g": nl.fiber_g,
            "sugar_g": nl.sugar_g,
            "sodium_mg": nl.sodium_mg,
        }
        ev = append_event(
            db,
            user_id=user.id,
            event_type="meal_logged",
            payload={
                "items": [
                    {
                        "name_as_said": nl.product_name or "Scanned packaged product",
                        "product_name": nl.product_name or "Scanned packaged product",
                        "serving_size_g": nl.serving_size_g,
                        "basis": nl.basis,
                        "servings_eaten": nl.servings_eaten,
                        "qty": nl.servings_eaten,
                        "price_inr": nl.price_inr,
                        "source": "scanned_label",
                        "custom_nutrients": custom_nutrients,
                    }
                ],
                "raw_text": interp.raw_text,
            },
            provenance="user_stated",
        )
        created_ids.append(ev.id)
    elif p.meal_items:
        stored_resolved = json.loads(interp.resolved_json or "{}").get("meal_items", [])
        if body.resolved_meals is not None:
            if not body.resolved_meals:
                db.rollback()
                raise HTTPException(
                    status_code=422,
                    detail="resolved_meals cannot be empty when meal_items is non-empty.",
                )
            meal_payload_items = []
            for rm in body.resolved_meals:
                rm_dict = rm.model_dump(exclude_none=True)
                if rm.food_id is not None:
                    food = db.get(Food, rm.food_id)
                    if food is None:
                        db.rollback()
                        raise HTTPException(
                            status_code=422,
                            detail=f"Unknown food_id in resolved_meals: {rm.food_id}",
                        )
                    rm_dict["food_name"] = food.name
                meal_payload_items.append(rm_dict)
        elif stored_resolved:
            meal_payload_items = [dict(x) for x in stored_resolved]
            # Preserve user edits made to qty/unit/slot/name in ConfirmCard
            if len(meal_payload_items) == len(p.meal_items):
                for resolved_entry, edited_item in zip(meal_payload_items, p.meal_items):
                    resolved_entry["qty"] = edited_item.qty
                    resolved_entry["unit"] = edited_item.unit
                    resolved_entry["slot"] = edited_item.slot
                    if edited_item.name_as_said != resolved_entry.get("name_as_said"):
                        resolved_entry["name_as_said"] = edited_item.name_as_said
                        resolved_entry["food_id"] = None
                        resolved_entry["food_name"] = None
                        resolved_entry["status"] = "unresolved"
                        resolved_entry["confidence"] = 0.0
            else:
                meal_payload_items = [m.model_dump() for m in p.meal_items]
        else:
            meal_payload_items = [m.model_dump() for m in p.meal_items]
        ev = append_event(
            db,
            user_id=user.id,
            event_type="meal_logged",
            payload={"items": meal_payload_items, "raw_text": interp.raw_text},
            provenance="user_stated",
        )
        created_ids.append(ev.id)

    for c in p.constraints:
        if c.value is not None:
            ev = append_event(
                db,
                user_id=user.id,
                event_type="constraint_set",
                payload=c.model_dump(),
                provenance="user_stated",
            )
            created_ids.append(ev.id)

    has_readiness = (
        p.readiness.sleep_hours is not None
        or p.readiness.fatigue is not None
        or bool(p.readiness.soreness)
        or bool(p.readiness.pain)
    )
    if has_readiness:
        ev = append_event(
            db,
            user_id=user.id,
            event_type="readiness_reported",
            payload=p.readiness.model_dump(),
            provenance="user_stated",
        )
        created_ids.append(ev.id)

    for pain_item in p.readiness.pain:
        ev = append_event(
            db,
            user_id=user.id,
            event_type="safety_flag_raised",
            payload={"region": pain_item.region, "source": "user_confirmation"},
            provenance="user_stated",
        )
        created_ids.append(ev.id)

    if p.workout_reference.muscle or p.workout_reference.when:
        ev = append_event(
            db,
            user_id=user.id,
            event_type="workout_logged",
            payload=p.workout_reference.model_dump(),
            provenance="user_stated",
        )
        created_ids.append(ev.id)

    interp.status = "confirmed"
    existing_resolved = (interp.resolved_json or "").strip()
    if not existing_resolved or existing_resolved == "{}":
        interp.resolved_json = json.dumps(p.model_dump(), ensure_ascii=False)
    db.flush()

    plan_bundle = _persist_new_plan(db, user.id)
    snapshot = build_snapshot(db, user.id)
    events = list_user_events(db, user.id)
    return {
        "confirmed": True,
        "interpretation_id": interp.id,
        "events_created": created_ids,
        "snapshot_hash": snapshot.snapshot_hash,
        "snapshot": snapshot.model_dump(),
        "events": events,
        "plan_bundle": plan_bundle,
    }


@router.post("/interpret/{interpretation_id}/reject")
def reject_interpretation(
    interpretation_id: str,
    request: Request,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    _check_rate_limit(
        "interpret_reject",
        f"{user.id}:{_client_ip(request)}",
        max_requests=30,
        window_seconds=60.0,
    )
    upd = db.execute(
        update(Interpretation)
        .where(
            Interpretation.id == interpretation_id,
            Interpretation.user_id == user.id,
            Interpretation.status == "pending",
        )
        .values(status="rejected")
    )
    if upd.rowcount == 0:
        interp = db.get(Interpretation, interpretation_id)
        if interp is None or interp.user_id != user.id:
            raise HTTPException(status_code=404, detail="Interpretation not found.")
        raise HTTPException(
            status_code=409,
            detail=f"Interpretation cannot be rejected in status '{interp.status}'.",
        )
    db.commit()
    return {"status": "rejected", "interpretation_id": interpretation_id}


# --- Day 2: Nutrition & Food Search Routes ---



@router.post("/tts")
async def text_to_speech(
    body: TTSRequest,
    request: Request,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, profile = await run_in_threadpool(_require_user, db, x_user_id, authorization, ripple_session)
    _check_rate_limit("tts", f"{user.id}:{_client_ip(request)}", max_requests=30, window_seconds=60.0)
    _require_consent(profile)
    lang = normalize_language_code(body.language_code or profile.preferred_language)
    text_to_speak = body.text
    was_translated = False
    if body.translate and lang != "en-IN":
        try:
            text_to_speak, was_translated = await translate_text(
                body.text, source_language_code="en-IN", target_language_code=lang
            )
        except SarvamError:
            text_to_speak, was_translated = body.text, False
    try:
        res = await synthesize_speech_cached(
            db,
            text_to_speak,
            speaker=body.speaker,
            language_code=lang,
            pace=body.pace,
        )
        res["language_code"] = lang
        res["translated"] = was_translated
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SarvamQuotaError as exc:
        raise HTTPException(status_code=402, detail="Voice synthesis quota exhausted.") from exc
    except SarvamRequestError as exc:
        raise HTTPException(status_code=400, detail="Invalid voice synthesis request.") from exc
    except (SarvamRateLimitError, SarvamUnavailableError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail="Voice synthesis is temporarily unavailable.") from exc


# --- Extended Sarvam Suite: Dictate, Document AI, Prism, Token Factory ---



@router.post("/voice/dictate")
async def voice_dictate(
    request: Request,
    file: UploadFile = File(...),
    language_code: str = Form("ta-IN"),
    context_text: str | None = Form(None),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, profile = await run_in_threadpool(_require_user, db, x_user_id, authorization, ripple_session)
    _check_rate_limit("voice_dictate", f"{user.id}:{_client_ip(request)}", max_requests=30, window_seconds=60.0)
    _require_consent(profile)
    raw_mime = (file.content_type or "audio/webm").split(";", 1)[0].strip().lower()
    if raw_mime not in ALLOWED_AUDIO_MIME_TYPES:
        raise HTTPException(status_code=415, detail=f"Unsupported audio type: {raw_mime}")
    audio_bytes = await _read_upload_bounded(file, settings.max_audio_bytes)
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio upload.")
    safe_name = _sanitize_upload_filename(file.filename)
    try:
        return await dictate_audio(
            audio_bytes,
            filename=safe_name,
            content_type=raw_mime,
            language_code=normalize_language_code(language_code or profile.preferred_language),
            context_text=context_text,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SarvamQuotaError as exc:
        logger.warning("voice_dictate upstream error: %s", type(exc).__name__)
        raise HTTPException(
            status_code=402,
            detail={"message": "Dictation quota exhausted.", "fallback": "manual"},
        ) from exc
    except SarvamRequestError as exc:
        logger.warning("voice_dictate upstream error: %s", type(exc).__name__)
        raise HTTPException(
            status_code=400,
            detail={"message": "Invalid dictation request.", "fallback": "manual"},
        ) from exc
    except (SarvamRateLimitError, SarvamUnavailableError, RuntimeError) as exc:
        logger.warning("voice_dictate upstream error: %s", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail={"message": "Dictation service is temporarily unavailable.", "fallback": "manual"},
        ) from exc


@router.post("/triage/prism")
async def prism_triage(
    body: PrismTriageRequest,
    request: Request,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, profile = await run_in_threadpool(_require_user, db, x_user_id, authorization, ripple_session)
    _check_rate_limit("triage_prism", f"{user.id}:{_client_ip(request)}", max_requests=30, window_seconds=60.0)
    if settings.sarvam_mode() != "live" or not profile.consent_sarvam_at:
        return deterministic_triage_fallback(body.text)
    try:
        return await triage_input_with_prism(body.text)
    except (SarvamError, RuntimeError):
        return deterministic_triage_fallback(body.text)


@router.post("/document/parse")
async def parse_document(
    request: Request,
    file: UploadFile = File(...),
    language_code: str = Form("en-IN"),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Parse hostel mess menu / nutrition label via Document AI → pending Interpretation for ConfirmCard."""
    user, profile = await run_in_threadpool(_require_user, db, x_user_id, authorization, ripple_session)
    _check_rate_limit("document_parse", f"{user.id}:{_client_ip(request)}", max_requests=30, window_seconds=60.0)
    _require_consent(profile)
    raw_mime = (file.content_type or "application/octet-stream").split(";", 1)[0].strip().lower()
    if raw_mime not in ALLOWED_DOC_MIME_TYPES:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported document type ({raw_mime}). Upload PDF, PNG, JPG, or WEBP.",
        )
    doc_bytes = await _read_upload_bounded(file, settings.max_audio_bytes)
    if not doc_bytes:
        raise HTTPException(status_code=400, detail="Uploaded document is empty.")
    safe_name = _sanitize_upload_filename(file.filename)
    try:
        doc_res = await parse_document_with_sarvam(
            doc_bytes,
            filename=safe_name,
            content_type=raw_mime,
            language_code=normalize_language_code(language_code),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SarvamQuotaError as exc:
        logger.warning("parse_document upstream error: %s", type(exc).__name__)
        raise HTTPException(
            status_code=402,
            detail={"message": "Document parsing quota exhausted.", "fallback": "manual"},
        ) from exc
    except (SarvamError, RuntimeError) as exc:
        logger.warning("parse_document upstream error: %s", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail={"message": "Document parsing service is temporarily unavailable.", "fallback": "manual"},
        ) from exc

    raw_doc_text = doc_res["text"]
    extracted_text = raw_doc_text[:2000]
    from app.interpret.nutrition_label import extract_nutrition_label_proposal

    nutrition_label, label_latency_ms = await extract_nutrition_label_proposal(raw_doc_text[:2500])
    if nutrition_label is not None:
        empty_proposal = RippleExtractionProposal()
        interp = Interpretation(
            id=f"int_{uuid.uuid4().hex[:16]}",
            user_id=user.id,
            raw_text=extracted_text,
            proposal_json=json.dumps(empty_proposal.model_dump(), ensure_ascii=False),
            resolved_json=json.dumps({"nutrition_label": nutrition_label}, ensure_ascii=False),
            status="pending",
            latency_ms=label_latency_ms,
            created_at=utc_now_iso(),
        )
        def _save_label_interp() -> None:
            db.add(interp)
            db.commit()
        await run_in_threadpool(_save_label_interp)
        return {
            "interpretation_id": interp.id,
            "status": "pending",
            "kind": "nutrition_label",
            "document_job_id": doc_res["job_id"],
            "raw_text": extracted_text,
            "nutrition_label": nutrition_label,
            "proposal": empty_proposal.model_dump(),
            "resolved_meals": [],
            "needs_clarification": [],
            "latency_ms": label_latency_ms,
            "attempts": 1,
        }

    try:
        ext = await extract_proposal(extracted_text)
    except SarvamQuotaError as exc:
        raise HTTPException(
            status_code=402,
            detail={"message": "Sarvam quota exhausted during meal extraction.", "fallback": "manual"},
        ) from exc
    except (SarvamError, RuntimeError) as exc:
        raise HTTPException(
            status_code=503,
            detail={"message": "Could not extract meal items right now.", "fallback": "manual"},
        ) from exc
    if not ext["ok"] or ext["proposal"] is None:
        from app.nutrition.recommendations import suggest_mess_addons

        try:
            _sc = json.loads(profile.standing_constraints_json or "{}")
            if not isinstance(_sc, dict):
                _sc = {}
        except (TypeError, ValueError):
            _sc = {}
        _km = str(_sc.get("kitchen_mode") or "full")
        _nf = bool(_sc.get("no_fridge", False))
        mess_addons = await run_in_threadpool(
            lambda: suggest_mess_addons(db, user.id, set(), kitchen_mode=_km, no_fridge=_nf)
        )
        return {
            "status": "parsed_only",
            "document_job_id": doc_res["job_id"],
            "raw_text": extracted_text,
            "nutrition_label": nutrition_label,
            "mess_addons": mess_addons,
            "error": ext.get("error"),
            "fallback": "manual",
        }
    proposal: RippleExtractionProposal = ext["proposal"]
    resolved = await resolve_meal_items(db, [m.model_dump() for m in proposal.meal_items])
    existing_ids = {r.get("food_id") for r in resolved if r.get("food_id")}
    from app.nutrition.recommendations import suggest_mess_addons

    try:
        _sc = json.loads(profile.standing_constraints_json or "{}")
        if not isinstance(_sc, dict):
            _sc = {}
    except (TypeError, ValueError):
        _sc = {}
    _km = str(_sc.get("kitchen_mode") or "full")
    _nf = bool(_sc.get("no_fridge", False))
    mess_addons = await run_in_threadpool(
        lambda: suggest_mess_addons(db, user.id, existing_ids, kitchen_mode=_km, no_fridge=_nf)
    )
    interp = Interpretation(
        id=f"int_{uuid.uuid4().hex[:16]}",
        user_id=user.id,
        raw_text=extracted_text,
        proposal_json=json.dumps(proposal.model_dump(), ensure_ascii=False),
        resolved_json=json.dumps({"meal_items": resolved}, ensure_ascii=False),
        status="pending",
        latency_ms=ext["latency_ms"],
        created_at=utc_now_iso(),
    )
    def _save_doc_interp() -> None:
        db.add(interp)
        db.commit()
    await run_in_threadpool(_save_doc_interp)
    return {
        "interpretation_id": interp.id,
        "status": "pending",
        "kind": "menu",
        "document_job_id": doc_res["job_id"],
        "raw_text": extracted_text,
        "nutrition_label": nutrition_label,
        "mess_addons": mess_addons,
        "proposal": proposal.model_dump(),
        "resolved_meals": resolved,
        "needs_clarification": proposal.needs_clarification,
        "latency_ms": ext["latency_ms"],
        "attempts": ext.get("attempts", 1),
    }




# --- Check-In Call Voice Agent (In-App Turn State Machine -> Pending Interpretation) ---

class CheckInTurnRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    step: CheckInStep = "readiness"
    user_text: str | None = Field(default=None, max_length=800)
    language_code: str | None = Field(default=None, max_length=16)


class CheckInCompleteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    turns: list[str] = Field(min_length=1, max_length=10)


@router.post("/checkin/turn")
async def checkin_call_turn(
    body: CheckInTurnRequest,
    request: Request,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Advance the 3-turn check-in call state machine (never mutates DB state)."""
    user, profile = await run_in_threadpool(_require_user, db, x_user_id, authorization, ripple_session)
    _check_rate_limit("checkin_turn", f"{user.id}:{_client_ip(request)}", max_requests=30, window_seconds=60.0)
    lang = normalize_language_code(body.language_code or profile.preferred_language)
    return await run_checkin_turn(
        body.step,
        body.user_text,
        language_code=lang,
        has_consent=bool(profile.consent_sarvam_at),
    )


@router.post("/checkin/complete")
async def checkin_call_complete(
    body: CheckInCompleteRequest,
    request: Request,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Extract structured proposal from the check-in call transcript into a pending Interpretation.

    Strictly preserves RIPPLE's invariant: NEVER mutates Plan or Event before user confirmation.
    """
    user, profile = await run_in_threadpool(_require_user, db, x_user_id, authorization, ripple_session)
    _check_rate_limit("checkin_complete", f"{user.id}:{_client_ip(request)}", max_requests=10, window_seconds=60.0)
    _require_consent(profile)
    combined = combine_checkin_transcript(body.turns)
    if not combined:
        raise HTTPException(status_code=400, detail="Check-in call transcript is empty.")

    try:
        result = await extract_proposal(combined)
    except SarvamQuotaError as exc:
        raise HTTPException(
            status_code=402,
            detail={"message": "Sarvam credits exhausted. Please enter updates manually.", "fallback": "manual"},
        ) from exc
    except (SarvamRateLimitError, SarvamUnavailableError, SarvamRequestError, RuntimeError) as exc:
        raise HTTPException(
            status_code=503,
            detail={"message": "Could not extract check-in call details right now.", "fallback": "manual"},
        ) from exc

    interp_id = f"int_{uuid.uuid4().hex[:16]}"
    if not result["ok"] or result["proposal"] is None:
        row = Interpretation(
            id=interp_id,
            user_id=user.id,
            raw_text=combined,
            proposal_json="{}",
            resolved_json="{}",
            status="failed",
            latency_ms=result["latency_ms"],
            created_at=utc_now_iso(),
        )
        def _save_failed_checkin() -> None:
            db.add(row)
            db.commit()

        await run_in_threadpool(_save_failed_checkin)
        return {
            "interpretation_id": interp_id,
            "status": "failed",
            "fallback": "manual",
            "error": result.get("error"),
            "raw_text": combined,
            "latency_ms": result["latency_ms"],
        }

    proposal: RippleExtractionProposal = result["proposal"]
    proposal_dict = proposal.model_dump()
    resolved_meals = await resolve_meal_items(db, proposal_dict.get("meal_items", []))
    row = Interpretation(
        id=interp_id,
        user_id=user.id,
        raw_text=combined,
        proposal_json=json.dumps(proposal_dict, ensure_ascii=False),
        resolved_json=json.dumps({"meal_items": resolved_meals}, ensure_ascii=False),
        status="pending",
        latency_ms=result["latency_ms"],
        created_at=utc_now_iso(),
    )

    def _save_pending_checkin() -> None:
        db.add(row)
        db.commit()

    await run_in_threadpool(_save_pending_checkin)
    return {
        "interpretation_id": interp_id,
        "status": "pending",
        "raw_text": combined,
        "proposal": proposal_dict,
        "resolved_meals": resolved_meals,
        "needs_clarification": proposal.needs_clarification,
        "latency_ms": result["latency_ms"],
        "attempts": result.get("attempts", 1),
    }


# --- Hosted Sarvam Voice Agent (Samvaad) Status, Analytics & Verified Webhook ---

@router.get("/checkin/agent/status")
def checkin_agent_status(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return non-secret hosted Samvaad Voice Agent status (never leaks API keys/secrets)."""
    _require_user(db, x_user_id, authorization, ripple_session)
    status = get_voice_agent_status()
    status["sarvam_mode"] = settings.sarvam_mode()
    return status


@router.get("/checkin/agent/interactions")
async def checkin_agent_interactions(
    limit: int = Query(default=5, ge=1, le=50),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Fetch recent sanitized Samvaad Voice Agent call records (PII stripped, read-only)."""
    _user, profile = await run_in_threadpool(_require_user, db, x_user_id, authorization, ripple_session)
    if settings.voice_agent_mode() != "live" or not profile.consent_sarvam_at:
        return {"mode": settings.voice_agent_mode(), "items": []}
    try:
        items = await list_recent_interactions(limit=limit)
    except SarvamQuotaError as exc:
        logger.warning("checkin_agent_interactions upstream error: %s", type(exc).__name__)
        raise HTTPException(status_code=402, detail="Voice agent quota exhausted.") from exc
    except SarvamAuthError as exc:
        raise HTTPException(status_code=503, detail="Samvaad authentication is misconfigured.") from exc
    except (SarvamRateLimitError, SarvamUnavailableError) as exc:
        logger.warning("checkin_agent_interactions upstream error: %s", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Voice agent service is temporarily unavailable.") from exc
    return {"mode": "live", "items": items}


@router.post("/checkin/agent/webhook")
async def checkin_agent_webhook(
    request: Request,
    sarvam_signature: str | None = Header(default=None, alias="Sarvam-Signature"),
    sarvam_timestamp: str | None = Header(default=None, alias="Sarvam-Timestamp"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Receive HMAC-SHA256 verified callbacks from Sarvam Samvaad.

    Security & safety invariants:
    - Fails closed (503 if SARVAM_WEBHOOK_SECRET unset, 401 if signature/timestamp invalid or stale).
    - NEVER mutates Event or Plan directly. Only stages a pending Interpretation for ConfirmCard
      if a valid user_id is explicitly present and Sarvam extraction succeeds.
    """
    _check_rate_limit("checkin_webhook", _client_ip(request), max_requests=60, window_seconds=60.0)
    if not settings.sarvam_webhook_secret:
        raise HTTPException(status_code=503, detail="Webhook signing secret is not configured.")

    raw_body = await request.body()
    if len(raw_body) > 512_000:
        raise HTTPException(status_code=413, detail="Webhook payload too large.")

    if not verify_webhook_signature(raw_body, sarvam_signature, sarvam_timestamp):
        raise HTTPException(status_code=401, detail="Invalid or expired webhook signature.")

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON webhook payload.") from exc

    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Webhook payload must be a JSON object.")

    interaction_id = str(payload.get("interaction_id") or "")[:128]
    summary_text = extract_transcript_from_webhook(payload)

    # Only stage a pending Interpretation if the caller maps to a real RIPPLE user_id
    raw_vars = payload.get("agent_variables") if isinstance(payload.get("agent_variables"), dict) else {}
    meta = payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {}
    target_user_id = str(meta.get("ripple_user_id") or raw_vars.get("ripple_user_id") or "").strip()

    if not target_user_id or not summary_text:
        return {
            "received": True,
            "staged": False,
            "interaction_id": interaction_id or None,
            "reason": "no_target_user_id" if not target_user_id else "empty_transcript",
        }

    def _lookup_user_and_consent() -> tuple[User | None, bool]:
        u = db.get(User, target_user_id)
        if u is None:
            return None, False
        prof = db.get(Profile, u.id)
        return u, bool(prof and prof.consent_sarvam_at)

    user, has_consent = await run_in_threadpool(_lookup_user_and_consent)
    if user is None or not has_consent:
        return {
            "received": True,
            "staged": False,
            "interaction_id": interaction_id or None,
            "reason": "user_not_found" if user is None else "consent_required",
        }

    interp_id = f"int_{uuid.uuid4().hex[:16]}"
    try:
        result = await extract_proposal(summary_text)
    except Exception as exc:
        logger.warning("checkin_agent_webhook extract_proposal failed: %s", type(exc).__name__)
        result = {"ok": False, "proposal": None, "latency_ms": 0}

    if result.get("ok") and result.get("proposal") is not None:
        proposal: RippleExtractionProposal = result["proposal"]
        proposal_dict = proposal.model_dump()
        resolved_meals = await resolve_meal_items(db, proposal_dict.get("meal_items", []))
        status = "pending"
    else:
        proposal_dict = {}
        resolved_meals = []
        status = "failed"

    row = Interpretation(
        id=interp_id,
        user_id=user.id,
        raw_text=summary_text,
        proposal_json=json.dumps(proposal_dict, ensure_ascii=False),
        resolved_json=json.dumps({"meal_items": resolved_meals}, ensure_ascii=False),
        status=status,
        latency_ms=int(result.get("latency_ms") or 0),
        created_at=utc_now_iso(),
    )

    def _save_webhook_interp() -> None:
        db.add(row)
        db.commit()

    await run_in_threadpool(_save_webhook_interp)
    return {
        "received": True,
        "staged": status == "pending",
        "interpretation_id": interp_id,
        "status": status,
        "interaction_id": interaction_id or None,
    }
