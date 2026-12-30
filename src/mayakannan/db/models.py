"""SQLAlchemy 2.0 ORM models for MayaKannan."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from mayakannan.config import (
    DEFAULT_BUBBLE_DURATION_SECONDS,
    DEFAULT_OFFLINE_FALLBACK_DELAY_SECONDS,
    DEFAULT_PERSONALITY_MODE,
    DEFAULT_PREFERRED_LANGUAGE,
    DEFAULT_TIMEZONE,
    DEFAULT_USER_DISPLAY_NAME,
    DEFAULT_USER_FULL_NAME,
    DEFAULT_VOICE_RATE,
    DEFAULT_VOICE_VOLUME,
    DEFAULT_WEEKDAY_ACTIVATION,
    DEFAULT_WEEKEND_ACTIVATION,
)
from .base import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AppSettings(Base):
    """Persistent singleton configuration row (id=1)."""

    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    user_display_name: Mapped[str] = mapped_column(
        String(80), nullable=False, default=DEFAULT_USER_DISPLAY_NAME
    )
    user_full_name: Mapped[str] = mapped_column(
        String(120), nullable=False, default=DEFAULT_USER_FULL_NAME
    )
    timezone: Mapped[str] = mapped_column(
        String(64), nullable=False, default=DEFAULT_TIMEZONE
    )
    weekday_activation_time: Mapped[str] = mapped_column(
        String(5), nullable=False, default=DEFAULT_WEEKDAY_ACTIVATION
    )
    weekend_activation_time: Mapped[str] = mapped_column(
        String(5), nullable=False, default=DEFAULT_WEEKEND_ACTIVATION
    )
    auto_startup_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    offline_fallback_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    offline_fallback_delay_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, default=DEFAULT_OFFLINE_FALLBACK_DELAY_SECONDS
    )
    character_visible: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    character_always_on_top: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    character_scale: Mapped[float] = mapped_column(
        Float, nullable=False, default=1.0
    )
    character_pos_x: Mapped[int | None] = mapped_column(Integer, nullable=True)
    character_pos_y: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Phase 2: character motion, personality, dialogue & optional local voice
    movement_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    animation_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    reduced_motion: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    personality_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default=DEFAULT_PERSONALITY_MODE
    )
    preferred_language: Mapped[str] = mapped_column(
        String(24), nullable=False, default=DEFAULT_PREFERRED_LANGUAGE
    )
    bubble_duration_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, default=DEFAULT_BUBBLE_DURATION_SECONDS
    )
    silent_mode: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    voice_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    voice_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    voice_volume: Mapped[float] = mapped_column(
        Float, nullable=False, default=DEFAULT_VOICE_VOLUME
    )
    voice_rate: Mapped[float] = mapped_column(
        Float, nullable=False, default=DEFAULT_VOICE_RATE
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )


class ActivationState(Base):
    """Persistent singleton activation state row (id=1)."""

    __tablename__ = "activation_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    last_welcome_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    last_activation_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_activation_reason: Mapped[str | None] = mapped_column(
        String(40), nullable=True
    )
    last_connectivity_state: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )


class ActivationLog(Base):
    """Append-only log of companion activations for diagnostics."""

    __tablename__ = "activation_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    local_date: Mapped[str] = mapped_column(String(10), nullable=False)
    reason: Mapped[str] = mapped_column(String(40), nullable=False)
    online: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    welcome_shown: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class DialogueHistory(Base):
    """Lightweight history of recent dialogue keys to reduce repetition."""

    __tablename__ = "dialogue_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    message_key: Mapped[str] = mapped_column(String(120), nullable=False)
    language: Mapped[str] = mapped_column(String(24), nullable=False)
    personality: Mapped[str] = mapped_column(String(32), nullable=False)
    emotion: Mapped[str] = mapped_column(String(32), nullable=False)
    shown_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
