from __future__ import annotations

import json
import logging
import math
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.interpret.extraction import strip_code_fences
from app.sarvam.client import SarvamError
from app.sarvam.llm import chat_json

logger = logging.getLogger(__name__)


class NutritionLabelFacts(BaseModel):
    """Structured Nutrition Facts extraction (unreadable cells remain None, never 0)."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    product_name: str | None = Field(default=None, max_length=120)
    basis: Literal["per_100g", "per_serving", "unknown"] = "unknown"
    serving_size_g: float | None = Field(default=None, ge=0.0, le=5000.0)
    kcal: float | None = Field(default=None, ge=0.0, le=10000.0)
    protein_g: float | None = Field(default=None, ge=0.0, le=1000.0)
    carbs_g: float | None = Field(default=None, ge=0.0, le=1000.0)
    fat_g: float | None = Field(default=None, ge=0.0, le=1000.0)
    fiber_g: float | None = Field(default=None, ge=0.0, le=1000.0)
    sugar_g: float | None = Field(default=None, ge=0.0, le=1000.0)
    sodium_mg: float | None = Field(default=None, ge=0.0, le=50000.0)


class NutritionLabelProposal(BaseModel):
    """User-confirmable scanned product / nutrition-label proposal."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    kind: Literal["nutrition_label", "menu"] = "nutrition_label"
    product_name: str | None = Field(default=None, max_length=120)
    serving_size_g: float | None = Field(default=None, gt=0.0, le=5000.0)
    basis: Literal["per_100g", "per_serving", "unknown"] = "unknown"
    kcal: float | None = Field(default=None, ge=0.0, le=10000.0)
    protein_g: float | None = Field(default=None, ge=0.0, le=1000.0)
    carbs_g: float | None = Field(default=None, ge=0.0, le=1000.0)
    fat_g: float | None = Field(default=None, ge=0.0, le=1000.0)
    fiber_g: float | None = Field(default=None, ge=0.0, le=1000.0)
    sugar_g: float | None = Field(default=None, ge=0.0, le=1000.0)
    sodium_mg: float | None = Field(default=None, ge=0.0, le=50000.0)
    servings_eaten: float = Field(default=1.0, gt=0.0, le=20.0)
    price_inr: float | None = Field(default=None, ge=0.0, le=10000.0)


class LabelSanityCheck(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    estimated_kcal: float | None = None
    printed_kcal: float | None = None
    divergence_pct: float | None = None
    has_warning: bool = False
    warning_message: str | None = None


_NUM = r"([0-9]+(?:\.[0-9]+)?)"


def _extract_first_float(pattern: str, text: str) -> float | None:
    m = re.search(pattern, text, flags=re.IGNORECASE)
    if not m:
        return None
    try:
        val = float(m.group(1))
    except ValueError:
        return None
    return val if math.isfinite(val) and val >= 0 else None


def check_label_kcal_consistency(
    facts: NutritionLabelFacts | NutritionLabelProposal,
    *,
    max_divergence_pct: float = 20.0,
) -> LabelSanityCheck:
    """Compare printed kcal against deterministic 4*P + 4*C + 9*F."""
    if facts.protein_g is None or facts.carbs_g is None or facts.fat_g is None:
        return LabelSanityCheck(
            estimated_kcal=None,
            printed_kcal=facts.kcal,
            divergence_pct=None,
            has_warning=False,
            warning_message=None,
        )
    est = round(4.0 * facts.protein_g + 4.0 * facts.carbs_g + 9.0 * facts.fat_g, 1)
    if facts.kcal is None or facts.kcal <= 0:
        return LabelSanityCheck(
            estimated_kcal=est,
            printed_kcal=facts.kcal,
            divergence_pct=None,
            has_warning=False,
            warning_message=None,
        )
    div_pct = round(abs(facts.kcal - est) / max(facts.kcal, 1.0) * 100.0, 1)
    warn = div_pct > max_divergence_pct
    msg = (
        f"Printed energy ({facts.kcal:.0f} kcal) diverges {div_pct:.1f}% from "
        f"4P + 4C + 9F estimate ({est:.0f} kcal). Please verify the label before logging."
        if warn
        else None
    )
    return LabelSanityCheck(
        estimated_kcal=est,
        printed_kcal=facts.kcal,
        divergence_pct=div_pct,
        has_warning=warn,
        warning_message=msg,
    )


def compute_macro_check(
    proposal: NutritionLabelFacts | NutritionLabelProposal,
    *,
    max_divergence_pct: float = 20.0,
) -> dict[str, Any]:
    """Deterministic macro_check shape required by ConfirmCard and API callers."""
    s = check_label_kcal_consistency(proposal, max_divergence_pct=max_divergence_pct)
    pct_diff: float | None = None
    if s.estimated_kcal is not None and s.printed_kcal is not None and s.printed_kcal > 0:
        pct_diff = round(((s.printed_kcal - s.estimated_kcal) / s.printed_kcal) * 100.0, 1)
    return {
        "expected_kcal": s.estimated_kcal,
        "printed_kcal": s.printed_kcal,
        "pct_diff": pct_diff,
        "warning": s.has_warning,
        "warning_message": s.warning_message,
    }


def _wrap_label_response(proposal: NutritionLabelProposal) -> dict[str, Any]:
    facts = NutritionLabelFacts(
        product_name=proposal.product_name,
        basis=proposal.basis,
        serving_size_g=proposal.serving_size_g,
        kcal=proposal.kcal,
        protein_g=proposal.protein_g,
        carbs_g=proposal.carbs_g,
        fat_g=proposal.fat_g,
        fiber_g=proposal.fiber_g,
        sugar_g=proposal.sugar_g,
        sodium_mg=proposal.sodium_mg,
    )
    sanity = check_label_kcal_consistency(proposal)
    macro_check = compute_macro_check(proposal)
    return {
        "proposal": proposal.model_dump(),
        "facts": facts.model_dump(),
        "sanity_check": sanity.model_dump(),
        "macro_check": macro_check,
        "requires_confirmation": True,
    }


def parse_nutrition_label_text(text: str) -> dict[str, Any] | None:
    """Detect and deterministically parse a packaged Nutrition Facts panel from OCR text.

    Leaves unreadable nutrients as None (never 0). Returns None when text does not look
    like a nutrition label.
    """
    cleaned = (text or "").strip()
    if not cleaned:
        return None
    low = cleaned.lower()
    has_marker = any(
        kw in low
        for kw in (
            "nutrition facts",
            "nutritional information",
            "nutrition information",
            "per 100g",
            "per 100 g",
            "per serving",
        )
    )
    if not has_marker:
        return None

    basis: Literal["per_100g", "per_serving", "unknown"] = "unknown"
    if re.search(r"per\s*100\s*g", low):
        basis = "per_100g"
    elif re.search(r"per\s*serv", low):
        basis = "per_serving"

    serving_size_g = _extract_first_float(rf"serving\s*size[^\d]{{0,12}}{_NUM}\s*g", cleaned)
    if serving_size_g is not None and serving_size_g <= 0:
        serving_size_g = None
    kcal = _extract_first_float(rf"(?:energy|calories)[^\d]{{0,18}}{_NUM}\s*k?cal", cleaned)
    protein_g = _extract_first_float(rf"protein[^\d]{{0,12}}{_NUM}\s*g", cleaned)
    carbs_g = _extract_first_float(rf"(?:total\s+)?carb(?:ohydrate)?s?[^\d]{{0,12}}{_NUM}\s*g", cleaned)
    fat_g = _extract_first_float(rf"(?:total\s+)?fat[^\d]{{0,12}}{_NUM}\s*g", cleaned)
    fiber_g = _extract_first_float(rf"(?:dietary\s+)?fib(?:er|re)[^\d]{{0,12}}{_NUM}\s*g", cleaned)
    sugar_g = _extract_first_float(rf"(?:total\s+)?sugars?[^\d]{{0,12}}{_NUM}\s*g", cleaned)
    sodium_mg = _extract_first_float(rf"sodium[^\d]{{0,12}}{_NUM}\s*mg", cleaned)

    extracted_count = sum(
        v is not None for v in (kcal, protein_g, carbs_g, fat_g, fiber_g, sugar_g, sodium_mg)
    )
    if extracted_count == 0:
        return None

    first_line = next((ln.strip() for ln in cleaned.splitlines() if ln.strip()), "")
    product_name = (
        first_line[:120]
        if first_line and not any(k in first_line.lower() for k in ("nutrition", "per 100", "per serv"))
        else None
    )

    proposal = NutritionLabelProposal(
        kind="nutrition_label",
        product_name=product_name,
        basis=basis,
        serving_size_g=serving_size_g,
        kcal=kcal,
        protein_g=protein_g,
        carbs_g=carbs_g,
        fat_g=fat_g,
        fiber_g=fiber_g,
        sugar_g=sugar_g,
        sodium_mg=sodium_mg,
        servings_eaten=1.0,
        price_inr=None,
    )
    return _wrap_label_response(proposal)


_LABEL_SYSTEM_PROMPT = """You extract structured JSON from OCR text of a packaged food Nutrition Facts label.
Return ONLY a single JSON object matching these keys exactly (no extra keys):
{
  "kind": "nutrition_label" | "menu",
  "product_name": string | null,
  "serving_size_g": number | null,
  "basis": "per_100g" | "per_serving" | "unknown",
  "kcal": number | null,
  "protein_g": number | null,
  "carbs_g": number | null,
  "fat_g": number | null,
  "fiber_g": number | null,
  "sugar_g": number | null,
  "sodium_mg": number | null,
  "servings_eaten": 1.0,
  "price_inr": null
}
STRICT RULES:
- Never guess, invent, or default unreadable/missing nutrients to 0. Use null.
- If the text is a restaurant/hostel menu (not a packaged Nutrition Facts label), return {"kind": "menu", "servings_eaten": 1.0}.
- All numeric values must be non-negative and finite."""


async def extract_nutrition_label_proposal(ocr_text: str) -> tuple[dict[str, Any] | None, int]:
    """Use Sarvam 105B (json_object) to extract a strict NutritionLabelProposal, with deterministic fallback."""
    cleaned = (ocr_text or "").strip()[:2500]
    if not cleaned:
        return None, 0

    det_fallback = parse_nutrition_label_text(cleaned)
    try:
        res = await chat_json(
            messages=[
                {"role": "system", "content": _LABEL_SYSTEM_PROMPT},
                {"role": "user", "content": cleaned},
            ],
        )
        latency_ms = int(res.get("latency_ms") or 0)
        raw_content = strip_code_fences(str(res.get("content") or ""))
        parsed = json.loads(raw_content)
        proposal = NutritionLabelProposal.model_validate(parsed)
        if proposal.kind == "menu":
            return None, latency_ms
        has_any = any(
            getattr(proposal, k) is not None
            for k in ("kcal", "protein_g", "carbs_g", "fat_g", "fiber_g", "sugar_g", "sodium_mg")
        )
        if not has_any:
            return det_fallback, latency_ms
        return _wrap_label_response(proposal), latency_ms
    except (SarvamError, ValueError, TypeError, ValidationError, RuntimeError) as exc:
        logger.warning("nutrition_label LLM extraction failed (%s); using deterministic parser.", type(exc).__name__)
        return det_fallback, 0
