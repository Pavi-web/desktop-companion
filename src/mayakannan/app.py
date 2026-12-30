"""Composition root and lifecycle manager for MayaKannan."""

from __future__ import annotations

import logging
import sys

from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMessageBox

from mayakannan.config import APP_NAME, AppPaths, get_app_paths
from mayakannan.core.clock import Clock, SystemClock
from mayakannan.core.connectivity import ConnectivityMonitor
from mayakannan.core.power_events import WindowsPowerEventFilter
from mayakannan.core.scheduler import EvaluationResult, ScheduleController, resolve_timezone
from mayakannan.core.single_instance import SingleInstanceGuard
from mayakannan.core.startup import WindowsStartupManager
from mayakannan.db import Database, Repository, run_migrations
from mayakannan.logging_setup import configure_logging
from mayakannan.ui.character_window import CharacterWindow
from mayakannan.ui.dashboard_window import DashboardWindow
from mayakannan.ui.settings_dialog import SettingsDialog
from mayakannan.ui.theme import PALETTE, build_stylesheet
from mayakannan.ui.tray import MayaKannanTray

logger = logging.getLogger(__name__)


def load_app_icon(paths: AppPaths) -> QIcon:
    """Load the generated MayaKannan tray/window icon, with a pastel fallback."""
    if paths.app_ico.exists():
        icon = QIcon(str(paths.app_ico))
        if not icon.isNull():
            return icon
    if paths.tray_icon.exists():
        icon = QIcon(str(paths.tray_icon))
        if not icon.isNull():
            return icon
    if paths.character_image.exists():
        icon = QIcon(str(paths.character_image))
        if not icon.isNull():
            return icon

    pix = QPixmap(64, 64)
    pix.fill(QColor(0, 0, 0, 0))
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor(PALETTE["lavender_deep"]))
    painter.setPen(QColor(PALETTE["pink"]))
    painter.drawEllipse(4, 4, 56, 56)
    painter.setPen(QColor("#FFFFFF"))
    painter.drawText(pix.rect(), 0x84, "MK")  # AlignCenter
    painter.end()
    return QIcon(pix)


class MayaKannanController(QObject):
    """Wires persistence, scheduler, connectivity, startup, tray, and windows."""

    def __init__(
        self,
        app: QApplication,
        paths: AppPaths,
        repository: Repository,
        *,
        clock: Clock | None = None,
        connectivity_monitor: ConnectivityMonitor | None = None,
        startup_manager: WindowsStartupManager | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.app = app
        self.paths = paths
        self.repository = repository
        self.clock: Clock = clock or SystemClock()
        self.icon = load_app_icon(paths)
        self._last_evaluation: EvaluationResult | None = None

        self.startup_manager = startup_manager or WindowsStartupManager(
            working_dir=paths.root_dir
        )
        self.scheduler = ScheduleController(
            repository=repository,
            clock=self.clock,
            parent=self,
        )
        self.connectivity = connectivity_monitor or ConnectivityMonitor(parent=self)

        settings = repository.get_settings()
        self.character_window = CharacterWindow(
            paths.character_image,
            scale=settings.character_scale,
            always_on_top=settings.character_always_on_top,
            saved_pos=(settings.character_pos_x, settings.character_pos_y),
        )
        self.dashboard_window = DashboardWindow(
            icon=self.icon,
            character_image=paths.character_image,
        )
        self.tray = MayaKannanTray(self.icon, parent=self)
        self._settings_dialog: SettingsDialog | None = None

        self._ui_refresh_timer = QTimer(self)
        self._ui_refresh_timer.setInterval(30_000)
        self._ui_refresh_timer.timeout.connect(self._refresh_dashboard_if_visible)

        self._power_filter = WindowsPowerEventFilter(on_wake=self.on_system_wake)
        self.app.installNativeEventFilter(self._power_filter)

        self._connect_signals()

    def _connect_signals(self) -> None:
        # Tray
        self.tray.open_requested.connect(self.open_companion)
        self.tray.hide_requested.connect(self.hide_companion)
        self.tray.settings_requested.connect(self.open_settings)
        self.tray.exit_requested.connect(self.exit_app)

        # Character window
        self.character_window.position_changed.connect(self.repository.save_character_position)
        self.character_window.open_dashboard_requested.connect(self.open_companion)
        self.character_window.open_settings_requested.connect(self.open_settings)
        self.character_window.hide_requested.connect(self.hide_character)

        # Dashboard
        self.dashboard_window.settings_requested.connect(self.open_settings)
        self.dashboard_window.toggle_character_requested.connect(self.toggle_character)
        self.dashboard_window.activate_now_requested.connect(self.activate_now)
        self.dashboard_window.hide_to_tray_requested.connect(self._refresh_dashboard)

        # Scheduler & connectivity
        self.scheduler.activated.connect(self._on_activated)
        self.scheduler.status_updated.connect(self._on_status_updated)
        self.connectivity.connectivity_changed.connect(self._on_connectivity_changed)
        self.connectivity.reconnected.connect(self._on_reconnected)

    def start(self, *, is_autostart: bool = False) -> None:
        """Start tray, connectivity monitoring, startup sync, and scheduler."""
        self.tray.show()
        self._sync_auto_startup()

        initial_eval = self.scheduler.start(is_startup=is_autostart)
        self._last_evaluation = initial_eval
        self.connectivity.start()
        self._ui_refresh_timer.start()
        self._refresh_dashboard()

        if not is_autostart:
            # Manual launch should always give Pavi immediate visual feedback.
            settings = self.repository.get_settings()
            if settings.character_visible:
                self.character_window.show()
            self.dashboard_window.show()
            self.dashboard_window.raise_()
            self.dashboard_window.activateWindow()
        else:
            # On autostart, remain silently in the system tray before the scheduled time.
            logger.info(
                "Autostart initialized silently (within_window_activated=%s).",
                initial_eval.should_activate,
            )

    def _sync_auto_startup(self) -> None:
        if not self.startup_manager.is_supported():
            return
        settings = self.repository.get_settings()
        if settings.auto_startup_enabled and not self.startup_manager.is_enabled():
            ok, msg = self.startup_manager.enable()
            logger.info("Auto-startup sync (enable): ok=%s msg=%s", ok, msg)
        elif not settings.auto_startup_enabled and self.startup_manager.is_enabled():
            ok, msg = self.startup_manager.disable()
            logger.info("Auto-startup sync (disable): ok=%s msg=%s", ok, msg)

    def on_system_wake(self) -> None:
        logger.info("System wake detected; re-checking connectivity and schedule.")
        self.connectivity.check_async()
        self.scheduler.notify_wake()
        self._refresh_dashboard()

    def _on_connectivity_changed(self, online: bool) -> None:
        self.scheduler.set_connectivity(online, is_reconnect=False)
        self._refresh_dashboard()

    def _on_reconnected(self) -> None:
        logger.info("Wi-Fi/network reconnected; re-evaluating activation schedule.")
        self.scheduler.set_connectivity(True, is_reconnect=True)
        self._refresh_dashboard()

    def _on_status_updated(self, result: EvaluationResult) -> None:
        self._last_evaluation = result
        self._refresh_dashboard()

    def _on_activated(self, reason: str, show_welcome: bool) -> None:
        settings = self.repository.get_settings()
        if settings.character_visible:
            self.character_window.show()
            self.character_window.raise_()

        if show_welcome:
            self.dashboard_window.show()
            self.dashboard_window.raise_()
            self.dashboard_window.activateWindow()
            if reason != "manual":
                self.tray.notify(
                    f"Hey {settings.user_display_name}!",
                    "MayaKannan is here for your daily check-in.",
                )
        self._refresh_dashboard()

    def activate_now(self) -> None:
        """Manually trigger companion activation."""
        self.scheduler.trigger_manual()

    def open_companion(self) -> None:
        """Show both the dashboard and desktop character (if enabled)."""
        settings = self.repository.get_settings()
        if settings.character_visible:
            self.character_window.show()
            self.character_window.raise_()
        self.dashboard_window.show()
        self.dashboard_window.raise_()
        self.dashboard_window.activateWindow()
        self._refresh_dashboard()

    def hide_companion(self) -> None:
        """Hide dashboard and desktop character silently to the system tray."""
        self.dashboard_window.hide()
        self.character_window.hide()

    def hide_character(self) -> None:
        self.repository.update_settings(character_visible=False)
        self.character_window.hide()
        self._refresh_dashboard()

    def toggle_character(self) -> None:
        settings = self.repository.get_settings()
        new_visible = not settings.character_visible
        self.repository.update_settings(character_visible=new_visible)
        if new_visible:
            self.character_window.show()
            self.character_window.raise_()
        else:
            self.character_window.hide()
        self._refresh_dashboard()

    def open_settings(self) -> None:
        if self._settings_dialog is not None and self._settings_dialog.isVisible():
            self._settings_dialog.raise_()
            self._settings_dialog.activateWindow()
            return

        settings = self.repository.get_settings()
        dialog = SettingsDialog(settings, icon=self.icon, parent=self.dashboard_window)
        dialog.settings_saved.connect(self.apply_settings)
        dialog.finished.connect(self._clear_settings_dialog)
        self._settings_dialog = dialog
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def _clear_settings_dialog(self) -> None:
        self._settings_dialog = None

    def apply_settings(self, changes: dict[str, object]) -> None:
        """Persist settings updates and apply them live across components."""
        previous = self.repository.get_settings()
        try:
            updated = self.repository.update_settings(**changes)
        except ValueError as exc:
            QMessageBox.warning(self.dashboard_window, "Invalid Settings", str(exc))
            return

        self.character_window.set_scale(updated.character_scale)
        self.character_window.set_always_on_top(updated.character_always_on_top)
        if updated.character_visible and (
            self.dashboard_window.isVisible() or not previous.character_visible
        ):
            self.character_window.show()
        elif not updated.character_visible:
            self.character_window.hide()

        if updated.auto_startup_enabled != previous.auto_startup_enabled and (
            self.startup_manager.is_supported()
        ):
            ok, msg = (
                self.startup_manager.enable()
                if updated.auto_startup_enabled
                else self.startup_manager.disable()
            )
            if not ok:
                QMessageBox.warning(
                    self.dashboard_window,
                    "Auto-Startup Update",
                    f"Could not update Windows Task Scheduler:\n{msg}",
                )

        self.scheduler.refresh_schedule()
        self._refresh_dashboard()

    def _refresh_dashboard_if_visible(self) -> None:
        if self.dashboard_window.isVisible():
            self._refresh_dashboard()

    def _refresh_dashboard(self) -> None:
        settings = self.repository.get_settings()
        state = self.repository.get_activation_state()
        tz = resolve_timezone(settings.timezone)
        local_now = self.clock.now(tz)
        self.dashboard_window.refresh(
            settings=settings,
            local_now=local_now,
            online=self.connectivity.is_online,
            character_visible=settings.character_visible,
            evaluation=self._last_evaluation,
            last_reason=state.last_activation_reason,
        )

    def shutdown(self) -> None:
        """Cleanly stop timers, background monitors, and remove native filters."""
        self._ui_refresh_timer.stop()
        self.scheduler.stop()
        self.connectivity.stop()
        self.tray.hide()
        self.app.removeNativeEventFilter(self._power_filter)
        self.character_window.hide()
        self.dashboard_window.hide()

    def exit_app(self) -> None:
        """Gracefully exit MayaKannan."""
        logger.info("User requested application exit.")
        self.shutdown()
        self.app.quit()


def run(argv: list[str] | None = None) -> int:
    """Launch the MayaKannan desktop application."""
    args = list(sys.argv[1:] if argv is None else argv)
    is_autostart = "--autostart" in args

    paths = get_app_paths()
    paths.ensure_dirs()
    configure_logging(paths.logs_dir)

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    app.setStyleSheet(build_stylesheet())

    guard = SingleInstanceGuard()
    if not guard.acquire(notify_existing=not is_autostart):
        logger.info("Another instance of MayaKannan is already running; exiting.")
        return 0

    try:
        run_migrations(paths.database_url, paths.alembic_ini, paths.alembic_dir)
        db = Database.from_path(paths.db_path)
        repository = Repository(db)
        repository.ensure_initialized()
    except Exception as exc:
        logger.exception("Failed to initialize MayaKannan database.")
        guard.release()
        QMessageBox.critical(
            None,
            "MayaKannan Startup Error",
            f"Could not initialize the local database:\n{exc}",
        )
        return 1

    controller = MayaKannanController(app, paths, repository)
    app.setWindowIcon(controller.icon)
    guard.activation_requested.connect(controller.open_companion)
    controller.start(is_autostart=is_autostart)

    try:
        exit_code = app.exec()
    finally:
        controller.shutdown()
        guard.release()
        db.dispose()

    return exit_code
