from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    username: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(256), nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[str] = mapped_column(String(40), nullable=False)


class Profile(Base):
    __tablename__ = "profiles"

    user_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    goal: Mapped[str] = mapped_column(String(64), nullable=False, default="muscle_gain")
    diet_type: Mapped[str] = mapped_column(String(64), nullable=False, default="eggetarian")
    allergens_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    experience_level: Mapped[str] = mapped_column(String(32), nullable=False, default="beginner")
    preferred_language: Mapped[str] = mapped_column(String(16), nullable=False, default="ta-IN")
    standing_constraints_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    consent_sarvam_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        Index("ix_events_user_type_occurred", "user_id", "event_type", "occurred_at"),
        Index("ix_events_user_occurred", "user_id", "occurred_at"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(48), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    provenance: Mapped[str] = mapped_column(String(32), nullable=False, default="user_stated")
    occurred_at: Mapped[str] = mapped_column(String(40), nullable=False)
    created_at: Mapped[str] = mapped_column(String(40), nullable=False)


class Food(Base):
    __tablename__ = "foods"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    diet_tags_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    serving_unit: Mapped[str] = mapped_column(String(32), nullable=False)
    grams_per_unit: Mapped[float] = mapped_column(Float, nullable=False)
    approx_price_inr: Mapped[float] = mapped_column(Float, nullable=False)
    price_source: Mapped[str] = mapped_column(String(32), nullable=False, default="manual_estimate")
    source_name: Mapped[str] = mapped_column(String(64), nullable=False)
    source_version: Mapped[str] = mapped_column(String(32), nullable=False)


class FoodAlias(Base):
    __tablename__ = "food_aliases"
    __table_args__ = (
        Index("ix_food_aliases_norm", "alias_normalized"),
        UniqueConstraint("food_id", "alias_normalized", name="uq_food_alias_food_norm"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    food_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("foods.id", ondelete="CASCADE"), nullable=False
    )
    alias_normalized: Mapped[str] = mapped_column(String(120), nullable=False)
    script: Mapped[str] = mapped_column(String(16), nullable=False, default="latn")
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="seed")


class FoodNutrient(Base):
    __tablename__ = "food_nutrients"

    food_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("foods.id", ondelete="CASCADE"), primary_key=True
    )
    nutrient_code: Mapped[str] = mapped_column(String(40), primary_key=True)
    per_100g: Mapped[float | None] = mapped_column(Float, nullable=True)
    source_name: Mapped[str] = mapped_column(String(64), nullable=False)
    source_version: Mapped[str] = mapped_column(String(32), nullable=False)


class DayStatus(Base):
    __tablename__ = "day_status"

    user_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    date: Mapped[str] = mapped_column(String(16), primary_key=True)
    is_complete: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    marked_by: Mapped[str] = mapped_column(String(16), nullable=False, default="user")


class Exercise(Base):
    __tablename__ = "exercises"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    primary_muscles_json: Mapped[str] = mapped_column(Text, nullable=False)
    secondary_muscles_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    direct_ratio: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    movement_pattern: Mapped[str] = mapped_column(String(48), nullable=False)
    equipment_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    is_compound: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    difficulty: Mapped[str] = mapped_column(String(24), nullable=False, default="beginner")
    risk_tags_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    home_suitable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    substitution_group: Mapped[str] = mapped_column(String(64), nullable=False)
    setup_min: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    work_min_per_set: Mapped[float] = mapped_column(Float, nullable=False, default=0.75)
    rest_sec: Mapped[int] = mapped_column(Integer, nullable=False, default=90)
    cues: Mapped[str] = mapped_column(Text, nullable=False, default="")


class UserFoodPriceOverride(Base):
    __tablename__ = "user_food_price_overrides"
    __table_args__ = (
        UniqueConstraint("user_id", "food_id", name="uq_user_food_price_override"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    food_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("foods.id", ondelete="CASCADE"), nullable=False, index=True
    )
    approx_price_inr: Mapped[float] = mapped_column(Float, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )


class Interpretation(Base):
    __tablename__ = "interpretations"
    __table_args__ = (Index("ix_interpretations_user_id", "user_id"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    proposal_json: Mapped[str] = mapped_column(Text, nullable=False)
    resolved_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[str] = mapped_column(String(40), nullable=False)


class Plan(Base):
    __tablename__ = "plans"
    __table_args__ = (Index("ix_plans_user_date_created", "user_id", "date", "created_at"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    date: Mapped[str] = mapped_column(String(16), nullable=False)
    snapshot_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    rules_version: Mapped[str] = mapped_column(String(24), nullable=False, default="1.0.0")
    previous_plan_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("plans.id", ondelete="SET NULL"), nullable=True
    )
    snapshot_json: Mapped[str] = mapped_column(Text, nullable=False)
    plan_json: Mapped[str] = mapped_column(Text, nullable=False)
    diff_json: Mapped[str] = mapped_column(Text, nullable=False)
    trace_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[str] = mapped_column(String(40), nullable=False)


class RecommendationFeedback(Base):
    __tablename__ = "recommendation_feedback"
    __table_args__ = (
        Index("ix_rec_feedback_user_id", "user_id"),
        Index("ix_rec_feedback_plan_id", "plan_id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    plan_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("plans.id", ondelete="CASCADE"), nullable=False
    )
    target_type: Mapped[str] = mapped_column(String(24), nullable=False)
    target_id: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(24), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String(40), nullable=False)


class TTSCache(Base):
    __tablename__ = "tts_cache"

    cache_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    audio_bytes: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    codec: Mapped[str] = mapped_column(String(16), nullable=False, default="wav")
    created_at: Mapped[str] = mapped_column(String(40), nullable=False)
