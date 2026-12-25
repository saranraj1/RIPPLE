from __future__ import annotations

import math
from typing import Any

from app.context.snapshot import ContextSnapshot

# Prototype heuristic thresholds (NOT medical assessments)
RED_SLEEP_THRESHOLD_H = 4.5
AMBER_SLEEP_THRESHOLD_H = 6.0
RED_FATIGUE_THRESHOLD = 8
AMBER_FATIGUE_THRESHOLD = 6
AMBER_SORENESS_LEVEL = 3


def _safe_int_level(raw: Any) -> int:
    if raw is None:
        return 0
    try:
        val = float(raw)
        if not math.isfinite(val):
            return 0
        return int(val)
    except (TypeError, ValueError):
        return 0


def assess_readiness(snapshot: ContextSnapshot) -> dict[str, Any]:
    r = snapshot.readiness
    reasons: list[str] = []

    if r.pain:
        regions = ", ".join(
            (str(p.get("region")).strip() if p.get("region") is not None and str(p.get("region")).strip() else "joint")
            for p in r.pain
        )
        reasons.append(f"pain flag ({regions})")
        return {"level": "red", "reasons": reasons, "note": "Heuristic planning signal, not a medical assessment."}

    sleep_valid = r.sleep_hours is not None and math.isfinite(float(r.sleep_hours))
    fatigue_valid = r.fatigue is not None and math.isfinite(float(r.fatigue))

    if r.sleep_hours is not None and not sleep_valid:
        reasons.append("invalid sleep value (conservative amber)")
    if r.fatigue is not None and not fatigue_valid:
        reasons.append("invalid fatigue value (conservative amber)")

    if sleep_valid and float(r.sleep_hours) < RED_SLEEP_THRESHOLD_H:
        reasons.append(f"{r.sleep_hours:g}h sleep (< {RED_SLEEP_THRESHOLD_H}h)")
    if fatigue_valid and float(r.fatigue) >= RED_FATIGUE_THRESHOLD:
        reasons.append(f"fatigue {r.fatigue}/10")
    if (sleep_valid and float(r.sleep_hours) < RED_SLEEP_THRESHOLD_H) or (
        fatigue_valid and float(r.fatigue) >= RED_FATIGUE_THRESHOLD
    ):
        return {"level": "red", "reasons": reasons, "note": "Heuristic planning signal, not a medical assessment."}

    if sleep_valid and float(r.sleep_hours) < AMBER_SLEEP_THRESHOLD_H:
        reasons.append(f"{r.sleep_hours:g}h sleep (< {AMBER_SLEEP_THRESHOLD_H}h)")
    if fatigue_valid and float(r.fatigue) >= AMBER_FATIGUE_THRESHOLD:
        reasons.append(f"fatigue {r.fatigue}/10")
    invalid_sore = False
    sore_high = []
    for s in r.soreness:
        raw_lvl = s.get("level")
        if raw_lvl is None:
            continue
        try:
            f_lvl = float(raw_lvl)
            if not math.isfinite(f_lvl):
                invalid_sore = True
                continue
        except (TypeError, ValueError):
            invalid_sore = True
            continue
        if int(f_lvl) >= AMBER_SORENESS_LEVEL:
            sore_high.append(s)
    if invalid_sore:
        reasons.append("invalid soreness value (conservative amber)")
    if sore_high:
        regs = ", ".join(str(s.get("region", "muscle")) for s in sore_high)
        reasons.append(f"{regs} sore")
    if reasons:
        return {"level": "amber", "reasons": reasons, "note": "Heuristic planning signal, not a medical assessment."}

    return {"level": "green", "reasons": ["normal recovery"], "note": "Heuristic planning signal, not a medical assessment."}
