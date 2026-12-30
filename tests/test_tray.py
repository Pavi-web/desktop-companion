"""pytest-qt tests for system tray menu actions and silent background mode."""

from __future__ import annotations

from PySide6.QtGui import QIcon

from mayakannan.ui.tray import MayaKannanTray


def test_tray_exposes_required_actions_and_emits_signals(qtbot) -> None:
    tray = MayaKannanTray(QIcon())
    labels = [a.text() for a in tray.menu.actions() if not a.isSeparator()]
    assert labels == ["Open", "Hide", "Settings", "Exit"]

    with qtbot.waitSignal(tray.open_requested, timeout=1000):
        tray.open_action.trigger()
    with qtbot.waitSignal(tray.hide_requested, timeout=1000):
        tray.hide_action.trigger()
    with qtbot.waitSignal(tray.settings_requested, timeout=1000):
        tray.settings_action.trigger()
    with qtbot.waitSignal(tray.exit_requested, timeout=1000):
        tray.exit_action.trigger()
