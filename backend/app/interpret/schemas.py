from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class MealItemProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name_as_said: str = Field(min_length=1, max_length=120)
    qty: float | None = Field(default=None, gt=0.0, le=50.0, allow_inf_nan=False)
    unit: str | None = Field(default=None, max_length=32)
    slot: Literal["breakfast", "lunch", "dinner", "snack"] | None = None


class ConstraintProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["time_min", "budget_inr", "gym_ok", "equipment"]
    value: Any = None
    scope: Literal["today", "this_week", "standing"] = "today"
    applies_to: Literal["breakfast", "lunch", "dinner", "workout"] | None = None

    @model_validator(mode="after")
    def _validate_value_for_type(self) -> ConstraintProposal:
        v = self.value
        if self.type == "time_min":
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise ValueError("time_min value must be an integer between 1 and 300")
            if isinstance(v, float) and (not v.is_integer()):
                raise ValueError("time_min value must be an integer between 1 and 300")
            iv = int(v)
            if not (1 <= iv <= 300):
                raise ValueError("time_min value must be between 1 and 300")
            self.value = iv
        elif self.type == "budget_inr":
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise ValueError("budget_inr value must be a finite number between 0 and 50000")
            fv = float(v)
            if fv != fv or fv in (float("inf"), float("-inf")) or not (0.0 <= fv <= 50000.0):
                raise ValueError("budget_inr value must be a finite number between 0 and 50000")
            self.value = iv_or_fv(v)
        elif self.type == "gym_ok":
            if not isinstance(v, bool):
                raise ValueError("gym_ok value must be a strict boolean")
        elif self.type == "equipment":
            if not isinstance(v, str):
                raise ValueError("equipment value must be a string (1-64 chars)")
            s = v.strip()
            if not (1 <= len(s) <= 64):
                raise ValueError("equipment value must be between 1 and 64 characters")
            self.value = s
        return self


def iv_or_fv(v: int | float) -> int | float:
    return int(v) if isinstance(v, int) or (isinstance(v, float) and v.is_integer()) else float(v)


class SorenessItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    region: str = Field(min_length=1, max_length=64)
    level: int = Field(ge=1, le=5)


class PainItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    region: str = Field(min_length=1, max_length=64)


class ReadinessProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sleep_hours: float | None = Field(default=None, ge=0.0, le=24.0, allow_inf_nan=False)
    fatigue: int | None = Field(default=None, ge=0, le=10)
    soreness: list[SorenessItem] = Field(default_factory=list, max_length=20)
    pain: list[PainItem] = Field(default_factory=list, max_length=20)


class WorkoutReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    muscle: str | None = Field(default=None, max_length=64)
    when: str | None = Field(default=None, max_length=32)


class RippleExtractionProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intents: list[Literal["log_meal", "set_constraint", "report_readiness", "ask_plan"]] = Field(
        default_factory=list, max_length=10
    )
    meal_items: list[MealItemProposal] = Field(default_factory=list, max_length=30)
    constraints: list[ConstraintProposal] = Field(default_factory=list, max_length=20)
    readiness: ReadinessProposal = Field(default_factory=ReadinessProposal)
    workout_reference: WorkoutReference = Field(default_factory=WorkoutReference)
    needs_clarification: list[str] = Field(default_factory=list, max_length=10)
