from __future__ import annotations

import asyncio
import logging
import random
import re
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx

from app.core.config import settings
from app.core.languages import normalize_language_code
from app.sarvam.client import SarvamError, SarvamUnavailableError, sarvam_request

logger = logging.getLogger(__name__)

ALLOWED_DOC_MIME_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
}

MAX_DOC_POLL_ATTEMPTS = 12
DOC_POLL_INTERVAL_S = 1.5
DOC_POLL_DEADLINE_S = 45.0
_JOB_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


def _extract_markdown_text(payload: Any, *, depth: int = 0) -> str:
    """Safely pull parsed markdown/text from Sarvam Document AI results payload."""
    if depth > 8:
        return ""
    if isinstance(payload, str):
        return payload.strip()
    if not isinstance(payload, dict):
        return ""
    for key in ("markdown", "md", "text", "content"):
        val = payload.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    blocks = payload.get("blocks")
    if isinstance(blocks, list):
        ordered = sorted(
            (b for b in blocks if isinstance(b, dict)),
            key=lambda b: b.get("reading_order") if isinstance(b.get("reading_order"), (int, float)) else 0,
        )
        block_parts = [
            str(b.get("text")).strip()
            for b in ordered
            if isinstance(b.get("text"), str) and str(b.get("text")).strip()
        ]
        if block_parts:
            return "\n".join(block_parts)
    pages = payload.get("pages")
    if isinstance(pages, list):
        parts: list[str] = []
        for page in pages:
            if isinstance(page, dict):
                t = _extract_markdown_text(page, depth=depth + 1)
                if t:
                    parts.append(t)
        if parts:
            return "\n\n".join(parts)
    documents = payload.get("documents")
    if isinstance(documents, list):
        parts = [_extract_markdown_text(doc, depth=depth + 1) for doc in documents]
        joined = "\n\n".join(p for p in parts if p)
        if joined:
            return joined
    results = payload.get("results")
    if isinstance(results, dict):
        return _extract_markdown_text(results, depth=depth + 1)
    if isinstance(results, list):
        parts = [_extract_markdown_text(item, depth=depth + 1) for item in results]
        return "\n\n".join(p for p in parts if p)
    return ""


async def parse_document_with_sarvam(
    file_bytes: bytes,
    *,
    filename: str = "menu.jpg",
    content_type: str = "image/jpeg",
    language_code: str = "en-IN",
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Parse a hostel mess menu or nutrition label using Sarvam Document AI (/doc-ai/v1/job/parse)."""
    if not file_bytes:
        raise ValueError("Uploaded document is empty.")
    if len(file_bytes) > settings.max_audio_bytes:
        limit_mb = round(settings.max_audio_bytes / (1024 * 1024), 1)
        raise ValueError(f"Document exceeds maximum allowed size ({limit_mb} MB).")

    mime = (content_type or "application/octet-stream").split(";", 1)[0].strip().lower()
    if mime not in ALLOWED_DOC_MIME_TYPES:
        raise ValueError(f"Unsupported document type ({mime}). Upload PDF, PNG, JPG, or WEBP.")

    lang = normalize_language_code(language_code)
    safe_name = re.sub(r'["\r\n\x00-\x1f/\\:]+', "_", Path(filename or "document").name).strip()[:80] or "document"
    files: list[tuple[str, Any]] = [
        ("file", (safe_name, file_bytes, mime)),
        ("language", (None, lang)),
        ("output_format", (None, "md")),
    ]

    submit_resp = await sarvam_request(
        "POST",
        f"{settings.sarvam_base_url}/doc-ai/v1/job/parse",
        files=files,
        timeout_s=20.0,
        transport=transport,
    )
    try:
        submit_json = submit_resp.json()
    except ValueError as exc:
        raise SarvamUnavailableError("Document AI returned invalid JSON on submit.") from exc

    if not isinstance(submit_json, dict):
        raise SarvamUnavailableError("Document AI returned unexpected submit payload.")

    # Handle immediate inline result only when explicitly completed or containing markdown/pages
    submit_status = str(submit_json.get("status") or submit_json.get("job_state") or "").lower()
    has_structured_inline = any(
        k in submit_json for k in ("markdown", "md", "pages", "results")
    )
    inline_text = _extract_markdown_text(submit_json) if (has_structured_inline or submit_status in {"completed", "succeeded", "success", "done"}) else ""
    job_id = str(submit_json.get("job_id") or submit_json.get("id") or "").strip()
    if inline_text and not job_id:
        return {"job_id": None, "status": "completed", "text": inline_text[:6000]}
    if not job_id:
        raise SarvamUnavailableError("Document AI did not return a job_id.")
    if not _JOB_ID_RE.match(job_id):
        raise SarvamUnavailableError("Document AI returned an invalid job_id.")
    safe_job_id = quote(job_id, safe="")

    # Poll job status with a bounded wall-clock deadline
    last_status = "pending"
    invalid_json_count = 0
    deadline = time.monotonic() + DOC_POLL_DEADLINE_S
    for attempt in range(MAX_DOC_POLL_ATTEMPTS):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise SarvamUnavailableError("Document AI job timed out. Please paste the text manually.")
        status_resp = await sarvam_request(
            "GET",
            f"{settings.sarvam_base_url}/doc-ai/v1/job/{safe_job_id}/status",
            timeout_s=min(10.0, remaining),
            transport=transport,
        )
        try:
            st = status_resp.json()
            invalid_json_count = 0
        except ValueError:
            invalid_json_count += 1
            logger.warning("Document AI status poll returned invalid JSON (consecutive=%d).", invalid_json_count)
            if invalid_json_count >= 3:
                raise SarvamUnavailableError("Document AI returned repeated invalid status responses.")
            st = {}
        last_status = str((st.get("status") or st.get("job_state") or "") if isinstance(st, dict) else "").lower()
        if last_status in {"completed", "succeeded", "success", "done"}:
            break
        if last_status in {"failed", "error", "cancelled"}:
            raise SarvamError(f"Document AI job failed (status: {last_status}).")
        remaining_after = deadline - time.monotonic()
        if remaining_after <= 0:
            raise SarvamUnavailableError("Document AI job timed out. Please paste the text manually.")
        delay = min(DOC_POLL_INTERVAL_S * (1.5 ** attempt) + random.uniform(0.0, 0.3), remaining_after)
        await asyncio.sleep(delay)
    else:
        raise SarvamUnavailableError("Document AI job timed out. Please paste the text manually.")

    res_resp = await sarvam_request(
        "GET",
        f"{settings.sarvam_base_url}/doc-ai/v1/job/{safe_job_id}/results",
        timeout_s=15.0,
        transport=transport,
    )
    try:
        res_json = res_resp.json()
    except ValueError as exc:
        raise SarvamUnavailableError("Document AI returned invalid results JSON.") from exc

    parsed_text = _extract_markdown_text(res_json)
    if not parsed_text:
        raise SarvamUnavailableError("Document AI completed but extracted no readable text.")
    return {"job_id": job_id, "status": "completed", "text": parsed_text[:6000]}
