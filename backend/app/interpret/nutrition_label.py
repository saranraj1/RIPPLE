from __future__ import annotations

import math
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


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
    facts: NutritionLabelFacts,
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
        for kw in ("nutrition facts", "nutritional information", "nutrition information", "per 100g", "per 100 g", "per serving")
    )
    if not has_marker:
        return None

    basis: Literal["per_100g", "per_serving", "unknown"] = "unknown"
    if re.search(r"per\s*100\s*g", low):
        basis = "per_100g"
    elif re.search(r"per\s*serv", low):
        basis = "per_serving"

    serving_size_g = _extract_first_float(rf"serving\s*size[^\d]{{0,12}}{_NUM}\s*g", cleaned)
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

    facts = NutritionLabelFacts(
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
    )
    sanity = check_label_kcal_consistency(facts)
    return {
        "facts": facts.model_dump(),
        "sanity_check": sanity.model_dump(),
        "requires_confirmation": True,
    }
