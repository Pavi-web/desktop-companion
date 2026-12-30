"""Tests for duplicate-instance prevention via QLocalServer IPC."""

from __future__ import annotations

import subprocess
import sys
import uuid

from mayakannan.core.single_instance import SingleInstanceGuard


def test_second_instance_is_rejected_and_signals_primary(qtbot) -> None:
    key = f"MayaKannan-Test-{uuid.uuid4().hex}"
    primary = SingleInstanceGuard(key=key)
    activated: list[bool] = []
    primary.activation_requested.connect(lambda: activated.append(True))

    try:
        assert primary.acquire() is True
        assert primary.is_primary is True

        # Run the second instance in a separate Python process to match real Windows launches.
        code = (
            "import sys; "
            "from PySide6.QtWidgets import QApplication; "
            "from mayakannan.core.single_instance import SingleInstanceGuard; "
            "app = QApplication(sys.argv); "
            f"g = SingleInstanceGuard(key={key!r}); "
            "acquired = g.acquire(notify_existing=True, timeout_ms=1500); "
            "g.release(); "
            "sys.exit(0 if not acquired else 2)"
        )
        with qtbot.waitSignal(primary.activation_requested, timeout=4000):
            proc = subprocess.Popen(
                [sys.executable, "-c", code],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )

        returncode = proc.wait(timeout=5)
        assert returncode == 0, proc.stderr.read()
        assert activated == [True]
    finally:
        primary.release()
