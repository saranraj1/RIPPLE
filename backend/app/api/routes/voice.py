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

    chunks: list[bytes] = []
    total_bytes = 0
    while True:
        chunk = await file.read(AUDIO_READ_CHUNK_BYTES)
        if not chunk:
            break
        total_bytes += len(chunk)
        if total_bytes > settings.max_audio_bytes:
            raise HTTPException(status_code=413, detail="Audio file exceeds upload size limit.")
        chunks.append(chunk)
    audio_bytes = b"".join(chunks)
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Audio file is empty.")

    try:
        return await transcribe_audio(
            audio_bytes,
            filename=filename,
            content_type=content_type,
            language_code=language_code,
        )
    except SarvamQuotaError as exc:
        raise HTTPException(status_code=402, detail=str(exc)) from exc
    except SarvamAuthError as exc:
        raise HTTPException(status_code=503, detail="Sarvam AI authentication is misconfigured.") from exc
    except SarvamRequestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except (SarvamRateLimitError, SarvamUnavailableError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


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
        raise HTTPException(
            status_code=402,
            detail={"message": str(exc), "fallback": "manual"},
        ) from exc
    except SarvamAuthError as exc:
        raise HTTPException(
            status_code=503,
            detail={"message": "Sarvam AI authentication is misconfigured.", "fallback": "manual"},
        ) from exc
    except (SarvamRateLimitError, SarvamUnavailableError, SarvamRequestError) as exc:
        raise HTTPException(
            status_code=503,
            detail={"message": str(exc), "fallback": "manual"},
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
    assert interp is not None

    p = body.edited_proposal
    created_ids: list[str] = []

    if p.meal_items:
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
    audio_bytes = await _read_upload_bounded(file, settings.max_audio_bytes)
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio upload.")
    raw_mime = (file.content_type or "audio/webm").split(";", 1)[0].strip().lower()
    if raw_mime not in ALLOWED_AUDIO_MIME_TYPES:
        raise HTTPException(status_code=415, detail=f"Unsupported audio type: {raw_mime}")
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
        raise HTTPException(status_code=402, detail={"message": str(exc), "fallback": "manual"}) from exc
    except (SarvamRateLimitError, SarvamUnavailableError, SarvamRequestError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail={"message": str(exc), "fallback": "manual"}) from exc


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
    doc_bytes = await _read_upload_bounded(file, settings.max_audio_bytes)
    if not doc_bytes:
        raise HTTPException(status_code=400, detail="Uploaded document is empty.")
    raw_mime = (file.content_type or "application/octet-stream").split(";", 1)[0].strip().lower()
    if raw_mime not in ALLOWED_DOC_MIME_TYPES:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported document type ({raw_mime}). Upload PDF, PNG, JPG, or WEBP.",
        )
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
        raise HTTPException(status_code=402, detail={"message": str(exc), "fallback": "manual"}) from exc
    except (SarvamError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail={"message": str(exc), "fallback": "manual"}) from exc

    extracted_text = doc_res["text"][:2000]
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
        return {
            "status": "parsed_only",
            "document_job_id": doc_res["job_id"],
            "raw_text": extracted_text,
            "error": ext.get("error"),
            "fallback": "manual",
        }
    proposal: RippleExtractionProposal = ext["proposal"]
    resolved = await resolve_meal_items(db, [m.model_dump() for m in proposal.meal_items])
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
        "document_job_id": doc_res["job_id"],
        "raw_text": extracted_text,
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
