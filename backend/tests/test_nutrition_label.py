from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.interpret.nutrition_label import (
    NutritionLabelFacts,
    check_label_kcal_consistency,
    parse_nutrition_label_text,
)


def test_nutrition_label_facts_forbids_extra_and_nan():
    with pytest.raises(ValidationError):
        NutritionLabelFacts(kcal=100.0, unexpected_field=1)  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        NutritionLabelFacts(kcal=float("nan"))


def test_parse_label_preserves_null_never_zero():
    text = """
    Oats Bar
    Nutrition Information (per 100 g)
    Serving size: 40 g
    Energy: 380 kcal
    Protein: 12 g
    Carbohydrates: 60 g
    Total Fat: 10 g
    """
    parsed = parse_nutrition_label_text(text)
    assert parsed is not None
    assert parsed["requires_confirmation"] is True
    facts = parsed["facts"]
    assert facts["product_name"] == "Oats Bar"
    assert facts["basis"] == "per_100g"
    assert facts["serving_size_g"] == 40.0
    assert facts["kcal"] == 380.0
    assert facts["protein_g"] == 12.0
    assert facts["carbs_g"] == 60.0
    assert facts["fat_g"] == 10.0
    # Unreadable/missing fields remain None (never 0)
    assert facts["fiber_g"] is None
    assert facts["sugar_g"] is None
    assert facts["sodium_mg"] is None
    # 4*12 + 4*60 + 9*10 = 378 kcal vs 380 printed -> 0.5% divergence, no warning
    assert parsed["sanity_check"]["estimated_kcal"] == 378.0
    assert parsed["sanity_check"]["has_warning"] is False


def test_kcal_sanity_check_flags_high_divergence():
    facts = NutritionLabelFacts(kcal=500.0, protein_g=10.0, carbs_g=20.0, fat_g=5.0)
    # 4*10 + 4*20 + 9*5 = 165 kcal vs 500 printed -> 67% divergence
    sanity = check_label_kcal_consistency(facts)
    assert sanity.has_warning is True
    assert sanity.estimated_kcal == 165.0
    assert sanity.divergence_pct is not None and sanity.divergence_pct > 20.0
    assert sanity.warning_message is not None


def test_non_label_text_returns_none():
    assert parse_nutrition_label_text("Today mess menu: Idli, Sambar, Dosa") is None
