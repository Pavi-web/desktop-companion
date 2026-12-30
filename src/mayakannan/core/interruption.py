"""Interruption prevention guard (silent mode, quiet timer, cooldown, fullscreen)."""

from __future__ import annotations

import sys
import time
from typing import Callable

from mayakannan.config import DEFAULT_CONVERSATION_COOLDOWN_SECONDS


def is_fullscreen_app_active() -> bool:
    """Best-effort Windows check for fullscreen games, video, or presentations."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes

        # SHQueryUserNotificationState:
        # 2 = QUNS_BUSY, 3 = QUNS_RUNNING_D3D_FULL_SCREEN, 4 = QUNS_PRESENTATION_MODE
        state = ctypes.c_int(0)
        hr = ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state))
        if hr == 0 and state.value in (2, 3, 4):
            return True
    except Exception:
        pass
    return False


class InterruptionGuard:
    """Decides whether spontaneous interruptions, bubbles, or motion are allowed."""

    def __init__(
        self,
        *,
        cooldown_seconds: int = DEFAULT_CONVERSATION_COOLDOWN_SECONDS,
        monotonic_fn: Callable[[], float] | None = None,
        fullscreen_fn: Callable[[], bool] | None = None,
    ) -> None:
        self.cooldown_seconds = max(0, int(cooldown_seconds))
        self._monotonic = monotonic_fn or time.monotonic
        self._fullscreen_fn = fullscreen_fn or is_fullscreen_app_active
        self._quiet_until: float = 0.0
        self._last_bubble_shown_at: float | None = None
        self._last_dismissed_at: float | None = None
        self._bubble_active = False

    def set_quiet_for(self, seconds: float) -> None:
        """Temporarily silence MayaKannan for the requested duration."""
        self._quiet_until = max(self._quiet_until, self._monotonic() + max(0.0, seconds))

    def clear_quiet(self) -> None:
        self._quiet_until = 0.0

    def is_temporarily_quiet(self) -> bool:
        return self._monotonic() < self._quiet_until

    def mark_bubble_shown(self) -> None:
        self._bubble_active = True
        self._last_bubble_shown_at = self._monotonic()

    def mark_bubble_closed(self, *, dismissed_manually: bool = False) -> None:
        self._bubble_active = False
        if dismissed_manually:
            self._last_dismissed_at = self._monotonic()

    def can_show_bubble(
        self,
        *,
        manual: bool,
        silent_mode: bool,
        personality_mode: str,
    ) -> bool:
        """Manual clicks always work; spontaneous bubbles obey all quiet guards."""
        if manual:
            return True
        if silent_mode or personality_mode == "silent_focus":
            return False
        if self.is_temporarily_quiet():
            return False
        if self._bubble_active:
            return False
        if self._fullscreen_fn():
            return False

        now = self._monotonic()
        if self._last_bubble_shown_at is not None and (
            now - self._last_bubble_shown_at < self.cooldown_seconds
        ):
            return False
        if self._last_dismissed_at is not None and (
            now - self._last_dismissed_at < max(60.0, self.cooldown_seconds)
        ):
            return False
        return True

    def can_auto_move(
        self,
        *,
        movement_enabled: bool,
        silent_mode: bool,
        personality_mode: str,
        character_visible: bool,
        dashboard_or_settings_open: bool,
        is_dragging: bool,
    ) -> bool:
        if not movement_enabled or silent_mode or personality_mode == "silent_focus":
            return False
        if not character_visible or dashboard_or_settings_open or is_dragging:
            return False
        if self.is_temporarily_quiet() or self._fullscreen_fn():
            return False
        return True
