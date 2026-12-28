"""Regression tests for real root-cause fixes found by /investigate."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.api.routes.common import ResolvedMealItemRequest
from app.sarvam.doc_ai import _extract_markdown_text


def test_resolved_meal_item_accepts_clarification_fields() -> None:
    item = ResolvedMealItemRequest(
        name_as_said="dinner",
        food_id=None,
        food_name=None,
        qty=None,
        unit=None,
        slot="dinner",
        status="unresolved",
        confidence=0.0,
        candidates=[],
        needs_clarification=True,
        clarification_note="Please pick a food item.",
    )
    assert item.needs_clarification is True
    assert item.clarification_note == "Please pick a food item."


def test_resolved_meal_item_still_forbids_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        ResolvedMealItemRequest(
            name_as_said="idli",
            unexpected_extra_key="nope",  # type: ignore[call-arg]
        )


def test_doc_ai_extracts_ordered_blocks_from_documents_pages() -> None:
    payload = {
        "job_id": "abc-123",
        "type": "digitise",
        "status": "completed",
        "documents": [
            {
                "filename": "label.png",
                "status": "completed",
                "pages": [
                    {
                        "page_num": 1,
                        "status": "completed",
                        "blocks": [
                            {"text": "Protein: 12 g", "reading_order": 3},
                            {"text": "Nutrition Facts", "reading_order": 1},
                            {"text": "Energy: 180 kcal", "reading_order": 2},
                        ],
                    }
                ],
            }
        ],
    }
    text = _extract_markdown_text(payload)
    assert text == "Nutrition Facts\nEnergy: 180 kcal\nProtein: 12 g"
