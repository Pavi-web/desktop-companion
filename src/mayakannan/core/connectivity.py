"""Offline-first connectivity detector with non-blocking Qt worker checks."""

from __future__ import annotations

import logging
import socket
import sys
import threading
from typing import Callable

from PySide6.QtCore import QObject, QTimer, Signal

from mayakannan.config import DEFAULT_CONNECTIVITY_CHECK_INTERVAL_MS

logger = logging.getLogger(__name__)

# Standard public DNS endpoints checked solely via lightweight TCP handshake
# (zero data sent, no paid service, no API key).
_DEFAULT_PROBES: tuple[tuple[str, int], ...] = (
    ("1.1.1.1", 53),
    ("8.8.8.8", 53),
)


def probe_internet_connectivity(
    timeout: float = 1.5,
    probes: tuple[tuple[str, int], ...] = _DEFAULT_PROBES,
) -> bool:
    """Return True if a network connection appears reachable."""
    if sys.platform == "win32":
        try:
            import ctypes

            flags = ctypes.c_ulong(0)
            connected = ctypes.windll.wininet.InternetGetConnectedState(
                ctypes.byref(flags), 0
            )
            if not connected:
                return False
        except Exception:
            pass

    for host, port in probes:
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except OSError:
            continue
    return False


class ConnectivityMonitor(QObject):
    """Monitors connectivity in a background thread and emits transitions."""

    connectivity_changed = Signal(bool)
    reconnected = Signal()
    check_completed = Signal(bool)

    def __init__(
        self,
        probe_fn: Callable[[], bool] | None = None,
        interval_ms: int = DEFAULT_CONNECTIVITY_CHECK_INTERVAL_MS,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._probe_fn = probe_fn or probe_internet_connectivity
        self._online: bool | None = None
        self._in_flight = False
        self._stopped = False
        self._lock = threading.Lock()
        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self.check_async)
        self.check_completed.connect(self._on_check_completed)

    @property
    def is_online(self) -> bool:
        return bool(self._online)

    @property
    def has_checked(self) -> bool:
        return self._online is not None

    def start(self) -> None:
        self._stopped = False
        self.check_async()
        self._timer.start()

    def stop(self) -> None:
        self._stopped = True
        self._timer.stop()

    def check_async(self) -> None:
        with self._lock:
            if self._stopped or self._in_flight:
                return
            self._in_flight = True

        def _worker() -> None:
            online = False
            try:
                online = bool(self._probe_fn())
            except Exception as exc:
                logger.debug("Connectivity probe error: %s", exc)
            finally:
                with self._lock:
                    self._in_flight = False
                    should_emit = not self._stopped
                if should_emit:
                    self.check_completed.emit(online)

        threading.Thread(target=_worker, name="mayakannan-connectivity", daemon=True).start()

    def _on_check_completed(self, online: bool) -> None:
        if self._stopped:
            return
        previous = self._online
        self._online = online
        if previous is None or previous != online:
            logger.info("Connectivity state changed: %s -> %s", previous, online)
            self.connectivity_changed.emit(online)
            if previous is False and online is True:
                self.reconnected.emit()
