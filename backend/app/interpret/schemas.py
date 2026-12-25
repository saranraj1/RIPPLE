from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class MealItemProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name_as_said: str = Field(min_length=1, max_length=120)
    qty: float | None = Field(default=None, ge=0.0, le=50.0)
    unit: str | None = Field(default=None, max_length=32)
    slot: Literal["breakfast", "lunch", "dinner", "snack"] | None = None


class ConstraintProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["time_min", "budget_inr", "gym_ok", "equipment"]
    value: Any = None
    scope: Literal["today", "this_week", "standing"] = "today"
    applies_to: Literal["breakfast", "lunch", "dinner", "workout"] | None = None


class SorenessItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    region: str = Field(min_length=1, max_length=64)
    level: int = Field(ge=0, le=10)


class PainItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    region: str = Field(min_length=1, max_length=64)


class ReadinessProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sleep_hours: float | None = Field(default=None, ge=0.0, le=24.0)
    fatigue: int | None = Field(default=None, ge=0, le=10)
    soreness: list[SorenessItem] = Field(default_factory=list)
    pain: list[PainItem] = Field(default_factory=list)


class WorkoutReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    muscle: str | None = Field(default=None, max_length=64)
    when: str | None = Field(default=None, max_length=32)


class RippleExtractionProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intents: list[Literal["log_meal", "set_constraint", "report_readiness", "ask_plan"]] = Field(
        default_factory=list
    )
    meal_items: list[MealItemProposal] = Field(default_factory=list)
    constraints: list[ConstraintProposal] = Field(default_factory=list)
    readiness: ReadinessProposal = Field(default_factory=ReadinessProposal)
    workout_reference: WorkoutReference = Field(default_factory=WorkoutReference)
    needs_clarification: list[str] = Field(default_factory=list)
