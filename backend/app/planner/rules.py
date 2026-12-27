from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class TraceEntry:
    rule_id: str
    domain: str
    trigger: str
    effect: str
    provenance: str = "user_stated"
    assumption: str = "Prototype engineering heuristic."

    def to_dict(self) -> dict[str, str]:
        return {
            "rule_id": self.rule_id,
            "domain": self.domain,
            "trigger": self.trigger,
            "effect": self.effect,
            "provenance": self.provenance,
            "assumption": self.assumption,
        }


@dataclass
class TraceLog:
    entries: list[TraceEntry] = field(default_factory=list)

    def add(self, entry: TraceEntry) -> None:
        self.entries.append(entry)

    def to_list(self) -> list[dict[str, str]]:
        return [e.to_dict() for e in self.entries]


def compute_plan_diff(previous_plan: dict[str, Any] | None, new_plan: dict[str, Any]) -> dict[str, Any]:
    if not previous_plan:
        return {
            "has_previous": False,
            "workout_added": [],
            "workout_removed": [],
            "workout_modified": [],
            "workout_duration_min": {
                "from": new_plan["workout"]["estimated_min"],
                "to": new_plan["workout"]["estimated_min"],
            },
            "dinner_price_inr": {
                "from": new_plan["dinner"]["approx_price_inr"],
                "to": new_plan["dinner"]["approx_price_inr"],
            },
            "dinner_changed": False,
            "unchanged_items": [],
            "preserved": new_plan.get("preserved", []),
        }

    prev_workout = previous_plan.get("workout") or {}
    prev_dinner = previous_plan.get("dinner") or {}
    prev_ex = {e["id"]: e for e in (prev_workout.get("items") or []) if isinstance(e, dict) and "id" in e}
    new_ex = {e["id"]: e for e in new_plan["workout"]["items"]}

    added = [{"id": eid, "name": e["name"], "sets": e["sets"], "reps": e["reps"]} for eid, e in new_ex.items() if eid not in prev_ex]
    removed = [{"id": eid, "name": e["name"]} for eid, e in prev_ex.items() if eid not in new_ex]
    modified = []
    unchanged_items: list[dict[str, str]] = []
    for eid, e in new_ex.items():
        if eid in prev_ex:
            ex_changed = False
            for field_name in ("sets", "reps", "rir"):
                if prev_ex[eid].get(field_name) != e.get(field_name):
                    ex_changed = True
                    modified.append(
                        {
                            "id": eid,
                            "name": e["name"],
                            "field": field_name,
                            "from": prev_ex[eid].get(field_name),
                            "to": e.get(field_name),
                        }
                    )
            if not ex_changed:
                unchanged_items.append(
                    {
                        "domain": "workout",
                        "name": e["name"],
                        "reason": "Stayed unchanged from previous plan.",
                    }
                )

    prev_dinner_items = [i for i in (prev_dinner.get("items") or []) if isinstance(i, dict)]
    prev_dinner_ids = [i.get("food_id") for i in prev_dinner_items if i.get("food_id")]
    new_dinner_ids = [i["food_id"] for i in new_plan["dinner"]["items"]]
    prev_dinner_id_set = set(prev_dinner_ids)
    for item in new_plan["dinner"]["items"]:
        if item.get("food_id") in prev_dinner_id_set:
            unchanged_items.append(
                {
                    "domain": "dinner",
                    "name": item["name"],
                    "reason": "Retained in dinner plan across adaptation.",
                }
            )

    return {
        "has_previous": True,
        "workout_added": added,
        "workout_removed": removed,
        "workout_modified": modified,
        "workout_duration_min": {
            "from": prev_workout.get("estimated_min", new_plan["workout"]["estimated_min"]),
            "to": new_plan["workout"]["estimated_min"],
        },
        "dinner_price_inr": {
            "from": prev_dinner.get("approx_price_inr", new_plan["dinner"]["approx_price_inr"]),
            "to": new_plan["dinner"]["approx_price_inr"],
        },
        "dinner_changed": sorted(prev_dinner_ids) != sorted(new_dinner_ids),
        "dinner_from": [i.get("name", "") for i in prev_dinner_items],
        "dinner_to": [i["name"] for i in new_plan["dinner"]["items"]],
        "unchanged_items": unchanged_items,
        "preserved": new_plan.get("preserved", []),
    }
