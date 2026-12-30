"""End-to-end integration tests for MayaKannanController wiring & UX."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QApplication

from mayakannan.app import MayaKannanController
from mayakannan.config import AppPaths
from mayakannan.core.clock import FakeClock
from mayakannan.core.connectivity import ConnectivityMonitor
from mayakannan.db import Database, Repository, run_migrations

IST = ZoneInfo("Asia/Kolkata")


class _StubStartupManager:
    """Fake Task Scheduler manager so tests never modify the host OS."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self.calls: list[str] = []

    def is_supported(self) -> bool:
        return True

    def is_enabled(self) -> bool:
        return self.enabled

    def enable(self) -> tuple[bool, str]:
        self.enabled = True
        self.calls.append("enable")
        return True, "enabled"

    def disable(self) -> tuple[bool, str]:
        self.enabled = False
        self.calls.append("disable")
        return True, "disabled"


def _make_controller(
    qtbot,
    paths: AppPaths,
    clock: FakeClock,
    *,
    online: bool = True,
    startup: _StubStartupManager | None = None,
) -> tuple[MayaKannanController, Database, _StubStartupManager]:
    run_migrations(paths.database_url, paths.alembic_ini, paths.alembic_dir)
    db = Database.from_path(paths.db_path)
    repo = Repository(db)
    repo.ensure_initialized()

    stub_startup = startup or _StubStartupManager(enabled=True)
    monitor = ConnectivityMonitor(probe_fn=lambda: online, interval_ms=60_000)
    ctrl = MayaKannanController(
        QApplication.instance(),
        paths,
        repo,
        clock=clock,
        connectivity_monitor=monitor,
        startup_manager=stub_startup,
    )
    return ctrl, db, stub_startup


def test_autostart_before_schedule_stays_silent_and_activates_once(
    qtbot,
    temp_paths: AppPaths,
) -> None:
    # Friday 17:59 IST -> silent autostart
    clock = FakeClock(datetime(2027, 1, 1, 17, 59, 0, tzinfo=IST))
    ctrl, db, _ = _make_controller(qtbot, temp_paths, clock, online=True)
    try:
        ctrl.start(is_autostart=True)
        qtbot.waitUntil(lambda: ctrl.connectivity.has_checked, timeout=2000)

        assert not ctrl.dashboard_window.isVisible()
        assert not ctrl.character_window.isVisible()
        assert ctrl.tray.tray.isVisible()

        # Advance past 18:00 IST while running -> dashboard opens; floating sprite hides so it never overlaps.
        clock.advance(60)
        ctrl.scheduler.evaluate(trigger="scheduled")
        assert ctrl.dashboard_window.isVisible()
        assert not ctrl.character_window.isVisible()
        assert "Pavi" in ctrl.dashboard_window.greeting_label.text()

        # Minimizing dashboard restores the floating desktop character automatically.
        qtbot.mouseClick(ctrl.dashboard_window.tray_btn, Qt.MouseButton.LeftButton)
        assert not ctrl.dashboard_window.isVisible()
        assert ctrl.character_window.isVisible()

        # Hide via tray -> both windows hide cleanly.
        ctrl.tray.hide_action.trigger()
        assert not ctrl.dashboard_window.isVisible()
        assert not ctrl.character_window.isVisible()

        # Wake-up & Wi-Fi reconnect later same day must NOT re-open welcome dashboard.
        clock.advance(3600)
        ctrl.on_system_wake()
        ctrl.scheduler.set_connectivity(True, is_reconnect=True)
        assert not ctrl.dashboard_window.isVisible()
    finally:
        ctrl.shutdown()
        db.dispose()


def test_minimize_to_tray_button_actually_hides_dashboard(
    qtbot,
    temp_paths: AppPaths,
) -> None:
    clock = FakeClock(datetime(2026, 12, 30, 14, 0, 0, tzinfo=IST))
    ctrl, db, _ = _make_controller(qtbot, temp_paths, clock, online=False)
    try:
        ctrl.start(is_autostart=False)
        qtbot.waitUntil(lambda: ctrl.connectivity.has_checked, timeout=2000)
        assert ctrl.dashboard_window.isVisible()

        qtbot.mouseClick(ctrl.dashboard_window.tray_btn, Qt.MouseButton.LeftButton)
        assert not ctrl.dashboard_window.isVisible()

        # Clicking tray Open brings it right back.
        ctrl.tray.open_action.trigger()
        assert ctrl.dashboard_window.isVisible()
    finally:
        ctrl.shutdown()
        db.dispose()


def test_drag_position_and_settings_persist_across_restart(
    qtbot,
    temp_paths: AppPaths,
) -> None:
    clock = FakeClock(datetime(2026, 12, 30, 19, 0, 0, tzinfo=IST))
    ctrl1, db1, stub1 = _make_controller(qtbot, temp_paths, clock, online=True)
    try:
        ctrl1.start(is_autostart=False)
        qtbot.waitUntil(lambda: ctrl1.connectivity.has_checked, timeout=2000)
        # Minimize dashboard so the floating character is visible for dragging.
        ctrl1.dashboard_window.hide()
        assert ctrl1.character_window.isVisible()

        # Opening Settings must hide floating character; closing Settings restores it.
        ctrl1.open_settings()
        assert not ctrl1.character_window.isVisible()
        ctrl1._settings_dialog.close()
        assert ctrl1.character_window.isVisible()

        win = ctrl1.character_window
        center = QPoint(win.width() // 2, win.height() // 2)
        qtbot.mousePress(win, Qt.MouseButton.LeftButton, pos=center)
        qtbot.mouseMove(win, pos=center - QPoint(60, 50))
        qtbot.mouseRelease(win, Qt.MouseButton.LeftButton, pos=center - QPoint(60, 50))
        saved_x, saved_y = win.x(), win.y()

        # Update schedule & disable auto-startup through controller.
        ctrl1.apply_settings(
            {
                "weekday_activation_time": "19:30",
                "weekend_activation_time": "10:00",
                "auto_startup_enabled": False,
                "character_scale": 1.1,
            }
        )
        assert stub1.calls == ["disable"]
    finally:
        ctrl1.shutdown()
        db1.dispose()

    # Fresh restart must load persisted coordinates, schedule, scale, and startup flag.
    ctrl2, db2, _ = _make_controller(
        qtbot,
        temp_paths,
        clock,
        online=True,
        startup=_StubStartupManager(enabled=False),
    )
    try:
        s = ctrl2.repository.get_settings()
        assert (s.character_pos_x, s.character_pos_y) == (saved_x, saved_y)
        assert (ctrl2.character_window.x(), ctrl2.character_window.y()) == (saved_x, saved_y)
        assert s.weekday_activation_time == "19:30"
        assert s.weekend_activation_time == "10:00"
        assert s.auto_startup_enabled is False
        assert s.character_scale == 1.1
    finally:
        ctrl2.shutdown()
        db2.dispose()


def test_connectivity_monitor_suppresses_emission_after_stop(qtbot) -> None:
    import time

    def slow_probe() -> bool:
        time.sleep(0.15)
        return True

    emitted: list[bool] = []
    monitor = ConnectivityMonitor(probe_fn=slow_probe, interval_ms=60_000)
    monitor.check_completed.connect(emitted.append)
    monitor.check_async()
    monitor.stop()
    qtbot.wait(300)
    assert emitted == []
