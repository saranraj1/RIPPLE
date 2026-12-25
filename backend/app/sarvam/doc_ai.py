from __future__ import annotations

import asyncio
from typing import Any

import httpx

from app.core.config import settings
from app.core.languages import normalize_language_code
from app.sarvam.client import SarvamError, SarvamUnavailableError, sarvam_request

ALLOWED_DOC_MIME_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
}

MAX_DOC_POLL_ATTEMPTS = 12
DOC_POLL_INTERVAL_S = 1.5


def _extract_markdown_text(payload: Any) -> str:
    """Safely pull parsed markdown/text from Sarvam Document AI results payload."""
    if isinstance(payload, str):
        return payload.strip()
    if not isinstance(payload, dict):
        return ""
    for key in ("markdown", "md", "text", "content"):
        val = payload.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    pages = payload.get("pages")
    if isinstance(pages, list):
        parts: list[str] = []
        for page in pages:
            if isinstance(page, dict):
                t = page.get("markdown") or page.get("md") or page.get("text") or ""
                if isinstance(t, str) and t.strip():
                    parts.append(t.strip())
        if parts:
            return "\n\n".join(parts)
    results = payload.get("results")
    if isinstance(results, dict):
        return _extract_markdown_text(results)
    if isinstance(results, list):
        parts = [_extract_markdown_text(item) for item in results]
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
        raise ValueError("Document exceeds maximum allowed size (10 MB).")

    mime = (content_type or "application/octet-stream").split(";", 1)[0].strip().lower()
    if mime not in ALLOWED_DOC_MIME_TYPES:
        raise ValueError(f"Unsupported document type ({mime}). Upload PDF, PNG, JPG, or WEBP.")

    lang = normalize_language_code(language_code)
    files: list[tuple[str, Any]] = [
        ("file", (filename, file_bytes, mime)),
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

    # Handle immediate inline result if returned synchronously
    inline_text = _extract_markdown_text(submit_json)
    job_id = str(submit_json.get("job_id") or submit_json.get("id") or "").strip()
    if inline_text and not job_id:
        return {"job_id": None, "status": "completed", "text": inline_text[:6000]}
    if not job_id:
        raise SarvamUnavailableError("Document AI did not return a job_id.")

    # Poll job status
    last_status = "pending"
    for _ in range(MAX_DOC_POLL_ATTEMPTS):
        status_resp = await sarvam_request(
            "GET",
            f"{settings.sarvam_base_url}/doc-ai/v1/job/{job_id}/status",
            timeout_s=10.0,
            transport=transport,
        )
        try:
            st = status_resp.json()
        except ValueError:
            st = {}
        last_status = str((st.get("status") or st.get("job_state") or "") if isinstance(st, dict) else "").lower()
        if last_status in {"completed", "succeeded", "success", "done"}:
            break
        if last_status in {"failed", "error", "cancelled"}:
            raise SarvamError(f"Document AI job failed (status: {last_status}).")
        await asyncio.sleep(DOC_POLL_INTERVAL_S)
    else:
        raise SarvamUnavailableError("Document AI job timed out. Please paste the text manually.")

    res_resp = await sarvam_request(
        "GET",
        f"{settings.sarvam_base_url}/doc-ai/v1/job/{job_id}/results",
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
