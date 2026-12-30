"""Clock abstraction enabling deterministic simulated-time testing."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Protocol
from zoneinfo import ZoneInfo


class Clock(Protocol):
    """Provides timezone-aware wall time and monotonic seconds."""

    def now(self, tz: ZoneInfo) -> datetime:
        """Return the current time in the requested timezone."""

    def monotonic(self) -> float:
        """Return monotonic elapsed seconds for gap/delay measurement."""


class SystemClock:
    """Real system clock backed by datetime and time.monotonic."""

    def now(self, tz: ZoneInfo) -> datetime:
        return datetime.now(timezone.utc).astimezone(tz)

    def monotonic(self) -> float:
        return time.monotonic()


class FakeClock:
    """Mutable clock used in unit tests to simulate schedules, sleep, and rollover."""

    def __init__(self, current_utc: datetime, monotonic_seconds: float = 0.0) -> None:
        if current_utc.tzinfo is None:
            raise ValueError("FakeClock requires a timezone-aware datetime")
        self._current_utc = current_utc.astimezone(timezone.utc)
        self._monotonic = monotonic_seconds

    def now(self, tz: ZoneInfo) -> datetime:
        return self._current_utc.astimezone(tz)

    def monotonic(self) -> float:
        return self._monotonic

    def set_time(self, dt: datetime, *, advance_monotonic: float | None = None) -> None:
        if dt.tzinfo is None:
            raise ValueError("FakeClock requires a timezone-aware datetime")
        new_utc = dt.astimezone(timezone.utc)
        if advance_monotonic is not None:
            self._monotonic += advance_monotonic
        else:
            delta = (new_utc - self._current_utc).total_seconds()
            if delta > 0:
                self._monotonic += delta
        self._current_utc = new_utc

    def advance(self, seconds: float, *, real_monotonic_delta: float | None = None) -> None:
        from datetime import timedelta

        self._current_utc += timedelta(seconds=seconds)
        self._monotonic += seconds if real_monotonic_delta is None else real_monotonic_delta
