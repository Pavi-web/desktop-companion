"""Activation schedule policy engine and Qt timer controller."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from PySide6.QtCore import QObject, QTimer, Signal

from mayakannan.config import DEFAULT_HEARTBEAT_INTERVAL_MS, DEFAULT_TIMEZONE
from mayakannan.db.repository import Repository, SettingsSnapshot
from .clock import Clock, SystemClock

logger = logging.getLogger(__name__)

ActivationReason = Literal[
    "scheduled",
    "post_schedule_login",
    "wake",
    "reconnect",
    "offline_fallback",
    "manual",
]


def parse_hhmm(value: str) -> time:
    """Parse an HH:MM 24-hour string into a datetime.time object."""
    parts = value.strip().split(":")
    if len(parts) != 2:
        raise ValueError(f"Expected HH:MM time format, got {value!r}")
    hour, minute = int(parts[0]), int(parts[1])
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"Time out of range: {value!r}")
    return time(hour=hour, minute=minute)


def resolve_timezone(tz_name: str) -> ZoneInfo:
    """Resolve an IANA timezone name, falling back to Asia/Kolkata if invalid."""
    try:
        return ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        logger.warning("Unknown timezone %r; falling back to %s.", tz_name, DEFAULT_TIMEZONE)
        return ZoneInfo(DEFAULT_TIMEZONE)


def scheduled_time_for_date(local_dt: datetime, settings: SettingsSnapshot) -> time:
    """Return the activation threshold for the given local date (Mon-Fri vs Sat-Sun)."""
    if local_dt.weekday() < 5:
        return parse_hhmm(settings.weekday_activation_time)
    return parse_hhmm(settings.weekend_activation_time)


def scheduled_datetime_for_date(local_dt: datetime, settings: SettingsSnapshot) -> datetime:
    """Return the timezone-aware activation datetime for local_dt's calendar day."""
    threshold = scheduled_time_for_date(local_dt, settings)
    return local_dt.replace(
        hour=threshold.hour,
        minute=threshold.minute,
        second=0,
        microsecond=0,
    )


def next_scheduled_datetime(local_dt: datetime, settings: SettingsSnapshot) -> datetime:
    """Return the next upcoming scheduled activation datetime strictly after local_dt."""
    today_target = scheduled_datetime_for_date(local_dt, settings)
    if local_dt < today_target:
        return today_target
    tomorrow = local_dt + timedelta(days=1)
    return scheduled_datetime_for_date(tomorrow, settings)


def is_within_activation_window(local_dt: datetime, settings: SettingsSnapshot) -> bool:
    """Return True when local_dt is at or after today's scheduled activation time."""
    return local_dt >= scheduled_datetime_for_date(local_dt, settings)


@dataclass(frozen=True)
class EvaluationResult:
    """Outcome of evaluating whether MayaKannan should activate right now."""

    should_activate: bool
    show_welcome: bool
    reason: ActivationReason | None
    local_now: datetime
    next_activation_at: datetime
    waiting_for_connectivity: bool = False


class ActivationPolicyEngine:
    """Pure, deterministic state machine for MayaKannan's activation schedule."""

    def __init__(self, clock: Clock | None = None) -> None:
        self.clock: Clock = clock or SystemClock()
        self._waiting_since_monotonic: float | None = None
        self._pending_startup_activation = False
        self._last_wall_epoch: float | None = None
        self._last_monotonic: float | None = None

    def reset_offline_wait(self) -> None:
        self._waiting_since_monotonic = None
        self._pending_startup_activation = False

    def detect_sleep_gap(self, now_dt: datetime, threshold_seconds: float = 120.0) -> bool:
        """Detect wall-clock jumps indicating sleep/hibernate even without OS broadcasts."""
        wall_epoch = now_dt.timestamp()
        mono = self.clock.monotonic()
        detected = False
        if self._last_wall_epoch is not None and self._last_monotonic is not None:
            wall_delta = wall_epoch - self._last_wall_epoch
            mono_delta = mono - self._last_monotonic
            # Wall time jumped far ahead of elapsed ticks (or far past a heartbeat).
            if wall_delta > threshold_seconds and (
                wall_delta - mono_delta > threshold_seconds or wall_delta > threshold_seconds * 2
            ):
                detected = True
        self._last_wall_epoch = wall_epoch
        self._last_monotonic = mono
        return detected

    def evaluate(
        self,
        *,
        settings: SettingsSnapshot,
        last_welcome_date: str | None,
        online: bool,
        connectivity_known: bool,
        trigger: str = "tick",
    ) -> EvaluationResult:
        """Decide whether to activate and whether to display today's welcome."""
        tz = resolve_timezone(settings.timezone)
        local_now = self.clock.now(tz)
        today_iso = local_now.date().isoformat()
        next_at = next_scheduled_datetime(local_now, settings)

        if trigger == "manual":
            self._waiting_since_monotonic = None
            self._pending_startup_activation = False
            return EvaluationResult(
                should_activate=True,
                show_welcome=True,
                reason="manual",
                local_now=local_now,
                next_activation_at=next_at,
            )

        sleep_gap = self.detect_sleep_gap(local_now)
        effective_trigger = "wake" if sleep_gap and trigger == "tick" else trigger

        if not is_within_activation_window(local_now, settings):
            self._waiting_since_monotonic = None
            self._pending_startup_activation = False
            return EvaluationResult(
                should_activate=False,
                show_welcome=False,
                reason=None,
                local_now=local_now,
                next_activation_at=next_at,
            )

        # Welcome is guaranteed to show automatically only once per local calendar day.
        if last_welcome_date == today_iso:
            self._waiting_since_monotonic = None
            self._pending_startup_activation = False
            return EvaluationResult(
                should_activate=False,
                show_welcome=False,
                reason=None,
                local_now=local_now,
                next_activation_at=next_at,
            )

        # Resolve trigger reason for the audit log.
        def _reason_for(is_offline_fallback: bool = False) -> ActivationReason:
            if is_offline_fallback:
                return "offline_fallback"
            if effective_trigger == "startup" or (
                self._pending_startup_activation and effective_trigger == "tick"
            ):
                return "post_schedule_login"
            if effective_trigger == "wake":
                return "wake"
            if effective_trigger == "reconnect":
                return "reconnect"
            return "scheduled"

        # If connectivity is confirmed online, activate immediately.
        if online:
            reason = _reason_for()
            self._waiting_since_monotonic = None
            self._pending_startup_activation = False
            return EvaluationResult(
                should_activate=True,
                show_welcome=True,
                reason=reason,
                local_now=local_now,
                next_activation_at=next_at,
            )

        # For a live timer tick right at scheduled time, don't block Pavi when offline
        # if offline fallback is enabled and delay has been reached.
        now_mono = self.clock.monotonic()
        if self._waiting_since_monotonic is None:
            self._waiting_since_monotonic = now_mono
        if effective_trigger == "startup":
            self._pending_startup_activation = True

        waited = now_mono - self._waiting_since_monotonic
        if settings.offline_fallback_enabled and waited >= max(
            0, settings.offline_fallback_delay_seconds
        ):
            self._waiting_since_monotonic = None
            self._pending_startup_activation = False
            return EvaluationResult(
                should_activate=True,
                show_welcome=True,
                reason=_reason_for(is_offline_fallback=True),
                local_now=local_now,
                next_activation_at=next_at,
            )

        # Otherwise wait briefly for connectivity probe or Wi-Fi reconnection.
        return EvaluationResult(
            should_activate=False,
            show_welcome=False,
            reason=None,
            local_now=local_now,
            next_activation_at=next_at,
            waiting_for_connectivity=True,
        )


class ScheduleController(QObject):
    """Qt timer controller coordinating ActivationPolicyEngine and Repository."""

    activated = Signal(str, bool)  # reason, show_welcome
    status_updated = Signal(object)  # EvaluationResult

    def __init__(
        self,
        repository: Repository,
        *,
        clock: Clock | None = None,
        heartbeat_interval_ms: int = DEFAULT_HEARTBEAT_INTERVAL_MS,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.repository = repository
        self.clock: Clock = clock or SystemClock()
        self.engine = ActivationPolicyEngine(clock=self.clock)
        self._online = False
        self._connectivity_known = False

        self._heartbeat_timer = QTimer(self)
        self._heartbeat_timer.setInterval(heartbeat_interval_ms)
        self._heartbeat_timer.timeout.connect(lambda: self.evaluate(trigger="tick"))

        self._boundary_timer = QTimer(self)
        self._boundary_timer.setSingleShot(True)
        self._boundary_timer.timeout.connect(lambda: self.evaluate(trigger="scheduled"))

        self._fallback_timer = QTimer(self)
        self._fallback_timer.setSingleShot(True)
        self._fallback_timer.timeout.connect(lambda: self.evaluate(trigger="tick"))

    def start(self, *, is_startup: bool = False) -> EvaluationResult:
        """Start timers and perform the initial evaluation."""
        self._heartbeat_timer.start()
        return self.evaluate(trigger="startup" if is_startup else "tick")

    def stop(self) -> None:
        self._heartbeat_timer.stop()
        self._boundary_timer.stop()
        self._fallback_timer.stop()

    def set_connectivity(self, online: bool, *, is_reconnect: bool = False) -> EvaluationResult:
        """Update connectivity observation and re-evaluate if needed."""
        self._online = bool(online)
        self._connectivity_known = True
        self.repository.set_connectivity_state(online)
        trigger = "reconnect" if is_reconnect else "tick"
        return self.evaluate(trigger=trigger)

    def notify_wake(self) -> EvaluationResult:
        """Re-evaluate immediately after sleep/hibernate resume."""
        logger.info("ScheduleController received wake notification.")
        return self.evaluate(trigger="wake")

    def trigger_manual(self) -> EvaluationResult:
        """Activate MayaKannan immediately on user request."""
        return self.evaluate(trigger="manual")

    def refresh_schedule(self) -> EvaluationResult:
        """Re-evaluate after user updates schedule or timezone settings."""
        self.engine.reset_offline_wait()
        return self.evaluate(trigger="tick")

    def evaluate(self, *, trigger: str = "tick") -> EvaluationResult:
        """Evaluate policy, persist activations, re-arm timers, and emit signals."""
        settings = self.repository.get_settings()
        state = self.repository.get_activation_state()

        result = self.engine.evaluate(
            settings=settings,
            last_welcome_date=state.last_welcome_date,
            online=self._online,
            connectivity_known=self._connectivity_known,
            trigger=trigger,
        )

        if result.should_activate and result.reason is not None:
            local_date = result.local_now.date().isoformat()
            # Avoid overwriting last_welcome_date twice for a manual reopen on the same day.
            already_welcomed_today = state.last_welcome_date == local_date
            record_welcome = result.show_welcome and not already_welcomed_today
            self.repository.record_activation(
                occurred_at=result.local_now,
                local_date=local_date,
                reason=result.reason,
                online=self._online,
                welcome_shown=record_welcome,
                notes=f"trigger={trigger}",
            )
            logger.info(
                "Activating MayaKannan (reason=%s, show_welcome=%s, online=%s, local_time=%s)",
                result.reason,
                result.show_welcome,
                self._online,
                result.local_now.isoformat(),
            )
            self.activated.emit(result.reason, result.show_welcome)

        self._arm_timers(result, settings)
        self.status_updated.emit(result)
        return result

    def _arm_timers(self, result: EvaluationResult, settings: SettingsSnapshot) -> None:
        # Cap single-shot interval at ~24 days so QTimer 32-bit int never overflows.
        delta_ms = int((result.next_activation_at - result.local_now).total_seconds() * 1000)
        capped_ms = max(1_000, min(delta_ms + 500, 2_000_000_000))
        self._boundary_timer.start(capped_ms)

        if result.waiting_for_connectivity and settings.offline_fallback_enabled:
            delay_ms = max(1_000, settings.offline_fallback_delay_seconds * 1000 + 250)
            if not self._fallback_timer.isActive():
                self._fallback_timer.start(delay_ms)
        else:
            self._fallback_timer.stop()
