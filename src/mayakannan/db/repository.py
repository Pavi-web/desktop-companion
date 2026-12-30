"""Typed repository for persistent MayaKannan settings, state, and dialogue history."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import delete, select

from .models import ActivationLog, ActivationState, AppSettings, DialogueHistory
from .session import Database

VALID_PERSONALITY_MODES = frozenset({"best_friend", "strict", "soft", "silent_focus"})
VALID_LANGUAGES = frozenset({"en", "ml", "manglish", "mixed"})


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
    # Phase 2
    movement_enabled: bool = False
    animation_enabled: bool = True
    reduced_motion: bool = False
    personality_mode: str = "best_friend"
    preferred_language: str = "mixed"
    bubble_duration_seconds: int = 10
    silent_mode: bool = False
    voice_enabled: bool = False
    voice_name: str | None = None
    voice_volume: float = 0.7
    voice_rate: float = 0.0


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
        movement_enabled=row.movement_enabled,
        animation_enabled=row.animation_enabled,
        reduced_motion=row.reduced_motion,
        personality_mode=row.personality_mode,
        preferred_language=row.preferred_language,
        bubble_duration_seconds=row.bubble_duration_seconds,
        silent_mode=row.silent_mode,
        voice_enabled=row.voice_enabled,
        voice_name=row.voice_name,
        voice_volume=row.voice_volume,
        voice_rate=row.voice_rate,
    )


def _to_activation_snapshot(row: ActivationState) -> ActivationStateSnapshot:
    return ActivationStateSnapshot(
        last_welcome_date=row.last_welcome_date,
        last_activation_at=row.last_activation_at,
        last_activation_reason=row.last_activation_reason,
        last_connectivity_state=row.last_connectivity_state,
    )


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

    if "personality_mode" in changes:
        mode = str(changes["personality_mode"]).strip()
        if mode not in VALID_PERSONALITY_MODES:
            raise ValueError(f"Unsupported personality_mode: {mode!r}")
        changes["personality_mode"] = mode

    if "preferred_language" in changes:
        lang = str(changes["preferred_language"]).strip()
        if lang not in VALID_LANGUAGES:
            raise ValueError(f"Unsupported preferred_language: {lang!r}")
        changes["preferred_language"] = lang

    if "bubble_duration_seconds" in changes:
        dur = int(changes["bubble_duration_seconds"])
        if not (3 <= dur <= 60):
            raise ValueError(f"bubble_duration_seconds must be 3..60, got {dur}")
        changes["bubble_duration_seconds"] = dur

    if "voice_volume" in changes:
        vol = float(changes["voice_volume"])
        if not (0.0 <= vol <= 1.0):
            raise ValueError(f"voice_volume must be 0.0..1.0, got {vol}")
        changes["voice_volume"] = round(vol, 2)

    if "voice_rate" in changes:
        rate = float(changes["voice_rate"])
        if not (-1.0 <= rate <= 1.0):
            raise ValueError(f"voice_rate must be -1.0..1.0, got {rate}")
        changes["voice_rate"] = round(rate, 2)


class Repository:
    """Persistence facade for MayaKannan."""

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
            "movement_enabled",
            "animation_enabled",
            "reduced_motion",
            "personality_mode",
            "preferred_language",
            "bubble_duration_seconds",
            "silent_mode",
            "voice_enabled",
            "voice_name",
            "voice_volume",
            "voice_rate",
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

    def reset_character_position(self) -> SettingsSnapshot:
        """Clear saved position so MayaKannan returns to default bottom-right spot."""
        return self.update_settings(character_pos_x=None, character_pos_y=None)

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

    def record_dialogue_shown(
        self,
        *,
        message_key: str,
        language: str,
        personality: str,
        emotion: str,
        shown_at: datetime | None = None,
        max_history: int = 120,
    ) -> None:
        """Record a displayed dialogue key and prune old history rows."""
        ts = shown_at or datetime.now(timezone.utc)
        with self.db.session() as session:
            session.add(
                DialogueHistory(
                    message_key=message_key,
                    language=language,
                    personality=personality,
                    emotion=emotion,
                    shown_at=ts,
                )
            )
            session.flush()
            # Keep history bounded for clean performance & privacy.
            cutoff_ids = list(
                session.scalars(
                    select(DialogueHistory.id)
                    .order_by(DialogueHistory.id.desc())
                    .offset(max_history)
                ).all()
            )
            if cutoff_ids:
                session.execute(
                    delete(DialogueHistory).where(DialogueHistory.id.in_(cutoff_ids))
                )

    def get_recent_dialogue_keys(self, limit: int = 20) -> list[str]:
        """Return recent dialogue keys newest-first for duplicate avoidance."""
        with self.db.session() as session:
            stmt = (
                select(DialogueHistory.message_key)
                .order_by(DialogueHistory.id.desc())
                .limit(limit)
            )
            return list(session.scalars(stmt).all())
