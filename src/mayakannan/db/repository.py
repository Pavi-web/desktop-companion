"""Typed repository for persistent MayaKannan settings and activation state."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select

from .models import ActivationLog, ActivationState, AppSettings
from .session import Database


@dataclass(frozen=True)
class SettingsSnapshot:
    """Immutable snapshot of application settings for safe UI/scheduler reads."""

    user_display_name: str
    user_full_name: str
    timezone: str
    weekday_activation_time: str
    weekend_activation_time: str
    auto_startup_enabled: bool
    offline_fallback_enabled: bool
    offline_fallback_delay_seconds: int
    character_visible: bool
    character_always_on_top: bool
    character_scale: float
    character_pos_x: int | None
    character_pos_y: int | None


@dataclass(frozen=True)
class ActivationStateSnapshot:
    """Immutable snapshot of daily activation tracking."""

    last_welcome_date: str | None
    last_activation_at: datetime | None
    last_activation_reason: str | None
    last_connectivity_state: bool


@dataclass(frozen=True)
class ActivationLogEntry:
    """Immutable snapshot of a persisted activation audit log row."""

    id: int
    occurred_at: datetime
    local_date: str
    reason: str
    online: bool
    welcome_shown: bool
    notes: str | None


def _to_log_entry(row: ActivationLog) -> ActivationLogEntry:
    return ActivationLogEntry(
        id=row.id,
        occurred_at=row.occurred_at,
        local_date=row.local_date,
        reason=row.reason,
        online=row.online,
        welcome_shown=row.welcome_shown,
        notes=row.notes,
    )


def _validate_settings_changes(changes: dict[str, Any]) -> None:
    """Validate values before writing them to SQLite."""
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    for key in ("weekday_activation_time", "weekend_activation_time"):
        if key in changes:
            val = str(changes[key]).strip()
            parts = val.split(":")
            if len(parts) != 2 or not (parts[0].isdigit() and parts[1].isdigit()):
                raise ValueError(f"{key} must be in HH:MM format, got {val!r}")
            hour, minute = int(parts[0]), int(parts[1])
            if not (0 <= hour <= 23 and 0 <= minute <= 59):
                raise ValueError(f"{key} out of range: {val!r}")
            changes[key] = f"{hour:02d}:{minute:02d}"

    if "timezone" in changes:
        tz_name = str(changes["timezone"]).strip()
        try:
            ZoneInfo(tz_name)
        except (ZoneInfoNotFoundError, KeyError, ValueError) as exc:
            raise ValueError(f"Unknown IANA timezone: {tz_name!r}") from exc
        changes["timezone"] = tz_name

    if "offline_fallback_delay_seconds" in changes:
        delay = int(changes["offline_fallback_delay_seconds"])
        if not (0 <= delay <= 300):
            raise ValueError(f"offline_fallback_delay_seconds must be 0..300, got {delay}")
        changes["offline_fallback_delay_seconds"] = delay

    if "character_scale" in changes:
        scale = float(changes["character_scale"])
        if not (0.5 <= scale <= 2.0):
            raise ValueError(f"character_scale must be 0.5..2.0, got {scale}")
        changes["character_scale"] = round(scale, 2)


def _to_settings_snapshot(row: AppSettings) -> SettingsSnapshot:
    return SettingsSnapshot(
        user_display_name=row.user_display_name,
        user_full_name=row.user_full_name,
        timezone=row.timezone,
        weekday_activation_time=row.weekday_activation_time,
        weekend_activation_time=row.weekend_activation_time,
        auto_startup_enabled=row.auto_startup_enabled,
        offline_fallback_enabled=row.offline_fallback_enabled,
        offline_fallback_delay_seconds=row.offline_fallback_delay_seconds,
        character_visible=row.character_visible,
        character_always_on_top=row.character_always_on_top,
        character_scale=row.character_scale,
        character_pos_x=row.character_pos_x,
        character_pos_y=row.character_pos_y,
    )


def _to_activation_snapshot(row: ActivationState) -> ActivationStateSnapshot:
    return ActivationStateSnapshot(
        last_welcome_date=row.last_welcome_date,
        last_activation_at=row.last_activation_at,
        last_activation_reason=row.last_activation_reason,
        last_connectivity_state=row.last_connectivity_state,
    )


class Repository:
    """Persistence facade for MayaKannan Phase 1."""

    _EDITABLE_SETTINGS_FIELDS = frozenset(
        {
            "user_display_name",
            "user_full_name",
            "timezone",
            "weekday_activation_time",
            "weekend_activation_time",
            "auto_startup_enabled",
            "offline_fallback_enabled",
            "offline_fallback_delay_seconds",
            "character_visible",
            "character_always_on_top",
            "character_scale",
            "character_pos_x",
            "character_pos_y",
        }
    )

    def __init__(self, db: Database) -> None:
        self.db = db

    def ensure_initialized(self) -> None:
        """Ensure singleton settings and activation state rows exist."""
        with self.db.session() as session:
            if session.get(AppSettings, 1) is None:
                session.add(AppSettings(id=1))
            if session.get(ActivationState, 1) is None:
                session.add(ActivationState(id=1))

    def get_settings(self) -> SettingsSnapshot:
        """Return current persistent settings, seeding defaults if absent."""
        with self.db.session() as session:
            row = session.get(AppSettings, 1)
            if row is None:
                row = AppSettings(id=1)
                session.add(row)
                session.flush()
            return _to_settings_snapshot(row)

    def update_settings(self, **changes: Any) -> SettingsSnapshot:
        """Update one or more allowed settings fields atomically."""
        invalid = set(changes) - self._EDITABLE_SETTINGS_FIELDS
        if invalid:
            raise ValueError(f"Unsupported settings fields: {sorted(invalid)}")
        _validate_settings_changes(changes)

        with self.db.session() as session:
            row = session.get(AppSettings, 1)
            if row is None:
                row = AppSettings(id=1)
                session.add(row)
                session.flush()
            for key, value in changes.items():
                setattr(row, key, value)
            row.updated_at = datetime.now(timezone.utc)
            session.flush()
            return _to_settings_snapshot(row)

    def save_character_position(self, x: int, y: int) -> SettingsSnapshot:
        """Persist desktop character top-left coordinates."""
        return self.update_settings(character_pos_x=int(x), character_pos_y=int(y))

    def get_activation_state(self) -> ActivationStateSnapshot:
        """Return current daily activation state."""
        with self.db.session() as session:
            row = session.get(ActivationState, 1)
            if row is None:
                row = ActivationState(id=1)
                session.add(row)
                session.flush()
            return _to_activation_snapshot(row)

    def set_connectivity_state(self, online: bool) -> None:
        """Persist the latest observed connectivity state."""
        with self.db.session() as session:
            row = session.get(ActivationState, 1)
            if row is None:
                row = ActivationState(id=1)
                session.add(row)
                session.flush()
            row.last_connectivity_state = bool(online)

    def record_activation(
        self,
        *,
        occurred_at: datetime,
        local_date: str,
        reason: str,
        online: bool,
        welcome_shown: bool,
        notes: str | None = None,
    ) -> ActivationStateSnapshot:
        """Record an activation event and optionally mark today's welcome shown."""
        with self.db.session() as session:
            state = session.get(ActivationState, 1)
            if state is None:
                state = ActivationState(id=1)
                session.add(state)
                session.flush()

            state.last_activation_at = occurred_at
            state.last_activation_reason = reason
            state.last_connectivity_state = bool(online)
            if welcome_shown:
                state.last_welcome_date = local_date

            session.add(
                ActivationLog(
                    occurred_at=occurred_at,
                    local_date=local_date,
                    reason=reason,
                    online=bool(online),
                    welcome_shown=bool(welcome_shown),
                    notes=notes,
                )
            )
            session.flush()
            return _to_activation_snapshot(state)

    def list_activation_logs(self, limit: int = 20) -> list[ActivationLogEntry]:
        """Return most recent activation logs newest first as immutable snapshots."""
        with self.db.session() as session:
            stmt = (
                select(ActivationLog)
                .order_by(ActivationLog.id.desc())
                .limit(limit)
            )
            return [_to_log_entry(row) for row in session.scalars(stmt).all()]
