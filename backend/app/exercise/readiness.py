from __future__ import annotations

from typing import Any

from app.context.snapshot import ContextSnapshot

# Prototype heuristic thresholds (NOT medical assessments)
RED_SLEEP_THRESHOLD_H = 4.5
AMBER_SLEEP_THRESHOLD_H = 6.0
RED_FATIGUE_THRESHOLD = 8
AMBER_FATIGUE_THRESHOLD = 6
AMBER_SORENESS_LEVEL = 3


def assess_readiness(snapshot: ContextSnapshot) -> dict[str, Any]:
    r = snapshot.readiness
    reasons: list[str] = []

    if r.pain:
        regions = ", ".join(str(p.get("region", "joint")) for p in r.pain)
        reasons.append(f"pain flag ({regions})")
        return {"level": "red", "reasons": reasons, "note": "Heuristic planning signal, not a medical assessment."}

    if r.sleep_hours is not None and r.sleep_hours < RED_SLEEP_THRESHOLD_H:
        reasons.append(f"{r.sleep_hours:g}h sleep (< {RED_SLEEP_THRESHOLD_H}h)")
    if r.fatigue is not None and r.fatigue >= RED_FATIGUE_THRESHOLD:
        reasons.append(f"fatigue {r.fatigue}/10")
    if reasons:
        return {"level": "red", "reasons": reasons, "note": "Heuristic planning signal, not a medical assessment."}

    if r.sleep_hours is not None and r.sleep_hours < AMBER_SLEEP_THRESHOLD_H:
        reasons.append(f"{r.sleep_hours:g}h sleep (< {AMBER_SLEEP_THRESHOLD_H}h)")
    if r.fatigue is not None and r.fatigue >= AMBER_FATIGUE_THRESHOLD:
        reasons.append(f"fatigue {r.fatigue}/10")
    sore_high = [s for s in r.soreness if int(s.get("level", 0)) >= AMBER_SORENESS_LEVEL]
    if sore_high:
        regs = ", ".join(str(s.get("region", "muscle")) for s in sore_high)
        reasons.append(f"{regs} sore")
    if reasons:
        return {"level": "amber", "reasons": reasons, "note": "Heuristic planning signal, not a medical assessment."}

    return {"level": "green", "reasons": ["normal recovery"], "note": "Heuristic planning signal, not a medical assessment."}
