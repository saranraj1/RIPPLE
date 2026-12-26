from __future__ import annotations

import json
import re
from typing import Any

from app.db.models import Exercise

PAIN_TO_RISK_TAGS: dict[str, set[str]] = {
    "shoulder": {"shoulder_overhead", "shoulder_press", "shoulder_bench"},
    "rotator": {"shoulder_overhead", "shoulder_press", "shoulder_bench"},
    "cuff": {"shoulder_overhead", "shoulder_press", "shoulder_bench"},
    "deltoid": {"shoulder_overhead", "shoulder_press", "shoulder_bench"},
    "knee": {"knee_load"},
    "patella": {"knee_load"},
    "meniscus": {"knee_load"},
    "acl": {"knee_load"},
    "back": {"lower_back_load", "lower_back_shear"},
    "lumbar": {"lower_back_load", "lower_back_shear"},
    "spine": {"lower_back_load", "lower_back_shear"},
    "disc": {"lower_back_load", "lower_back_shear"},
    "sciatica": {"lower_back_load", "lower_back_shear"},
    "hip": {"knee_load", "lower_back_load", "lower_back_shear"},
    "hamstring": {"lower_back_load", "lower_back_shear"},
    "wrist": {"wrist_load"},
    "elbow": {"shoulder_press", "wrist_load"},
    "neck": {"shoulder_overhead"},
    "ankle": {"knee_load"},
    "achilles": {"knee_load"},
    "calf": {"knee_load"},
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
            if re.search(rf"\b{re.escape(key)}\b", region):
                excluded_tags |= tags
    return excluded_tags, regions


def unmapped_pain_regions(pain_items: list[dict[str, Any]]) -> list[str]:
    unmapped: list[str] = []
    for item in pain_items:
        region = str(item.get("region") or "").lower().strip()
        if not region:
            continue
        if not any(re.search(rf"\b{re.escape(key)}\b", region) for key in PAIN_TO_RISK_TAGS):
            unmapped.append(region)
    return unmapped


def is_exercise_safe(exercise: Exercise, excluded_tags: set[str]) -> bool:
    if not excluded_tags:
        return True
    tags = {t.lower() for t in json.loads(exercise.risk_tags_json or "[]")}
    return not bool(tags & excluded_tags)
