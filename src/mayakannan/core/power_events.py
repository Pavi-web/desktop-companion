"""Windows sleep/wake native event filter for PySide6."""

from __future__ import annotations

import logging
import sys
from typing import Callable

from PySide6.QtCore import QAbstractNativeEventFilter

logger = logging.getLogger(__name__)

WM_POWERBROADCAST = 0x0218
PBT_APMRESUMESUSPEND = 0x0007
PBT_APMRESUMEAUTOMATIC = 0x0012


class WindowsPowerEventFilter(QAbstractNativeEventFilter):
    """Detects Windows resume-from-sleep events and invokes a wake callback."""

    def __init__(self, on_wake: Callable[[], None]) -> None:
        super().__init__()
        self._on_wake = on_wake

    def nativeEventFilter(self, event_type, message):  # noqa: N802 - Qt override
        if sys.platform != "win32":
            return False, 0
        try:
            event_name = bytes(event_type).decode("ascii", errors="ignore")
            if event_name not in ("windows_generic_MSG", "windows_dispatcher_MSG"):
                return False, 0

            import ctypes
            from ctypes import wintypes

            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_POWERBROADCAST and msg.wParam in (
                PBT_APMRESUMEAUTOMATIC,
                PBT_APMRESUMESUSPEND,
            ):
                logger.info("Detected Windows wake event (wParam=0x%X).", msg.wParam)
                self._on_wake()
        except Exception as exc:
            logger.debug("Power event filter error: %s", exc)
        return False, 0
