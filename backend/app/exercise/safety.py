from __future__ import annotations

import json
from typing import Any

from app.db.models import Exercise

PAIN_TO_RISK_TAGS: dict[str, set[str]] = {
    "shoulder": {"shoulder_overhead", "shoulder_press", "shoulder_bench"},
    "knee": {"knee_load"},
    "back": {"lower_back_load", "lower_back_shear"},
    "wrist": {"wrist_load"},
    "elbow": {"shoulder_press", "wrist_load"},
    "neck": {"shoulder_overhead"},
    "ankle": {"knee_load"},
}

BEGINNER_MAX_SETS = 4


def active_risk_exclusions(pain_items: list[dict[str, Any]]) -> tuple[set[str], list[str]]:
    excluded_tags: set[str] = set()
    regions: list[str] = []
    for item in pain_items:
        region = str(item.get("region") or "").lower().strip()
        if not region:
            continue
        regions.append(region)
        for key, tags in PAIN_TO_RISK_TAGS.items():
            if key in region:
                excluded_tags |= tags
    return excluded_tags, regions


def is_exercise_safe(exercise: Exercise, excluded_tags: set[str]) -> bool:
    if not excluded_tags:
        return True
    tags = {t.lower() for t in json.loads(exercise.risk_tags_json or "[]")}
    return not bool(tags & excluded_tags)
