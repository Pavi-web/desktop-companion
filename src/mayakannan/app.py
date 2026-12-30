"""Composition root and lifecycle manager for MayaKannan (Phase 1 & Phase 2)."""

from __future__ import annotations

import logging
import sys

from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMessageBox

from mayakannan.config import APP_NAME, AppPaths, get_app_paths
from mayakannan.core.animation import (
    AnimationController,
    CharacterAssetRegistry,
    CharacterState,
)
from mayakannan.core.clock import Clock, SystemClock
from mayakannan.core.connectivity import ConnectivityMonitor
from mayakannan.core.dialogue import LocalDialogueService, PERSONALITY_LABELS
from mayakannan.core.interruption import InterruptionGuard
from mayakannan.core.movement import DesktopMovementController
from mayakannan.core.power_events import WindowsPowerEventFilter
from mayakannan.core.scheduler import EvaluationResult, ScheduleController, resolve_timezone
from mayakannan.core.single_instance import SingleInstanceGuard
from mayakannan.core.startup import WindowsStartupManager
from mayakannan.core.voice import LocalVoiceService
from mayakannan.db import Database, Repository, run_migrations
from mayakannan.logging_setup import configure_logging
from mayakannan.ui.character_window import CharacterWindow
from mayakannan.ui.conversation_bubble import ConversationBubble
from mayakannan.ui.dashboard_window import DashboardWindow
from mayakannan.ui.preview_dialog import DeveloperPreviewDialog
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
    """Wires persistence, scheduling, animation, movement, dialogue, voice, and UI."""

    def __init__(
        self,
        app: QApplication,
        paths: AppPaths,
        repository: Repository,
        *,
        clock: Clock | None = None,
        connectivity_monitor: ConnectivityMonitor | None = None,
        startup_manager: WindowsStartupManager | None = None,
        voice_service: LocalVoiceService | None = None,
        interruption_guard: InterruptionGuard | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.app = app
        self.paths = paths
        self.repository = repository
        self.clock: Clock = clock or SystemClock()
        self.icon = load_app_icon(paths)
        self._last_evaluation: EvaluationResult | None = None
        self._companion_active = False
        self._dashboard_open = False
        self._settings_open = False

        settings = repository.get_settings()

        self.startup_manager = startup_manager or WindowsStartupManager(
            working_dir=paths.root_dir
        )
        self.scheduler = ScheduleController(
            repository=repository,
            clock=self.clock,
            parent=self,
        )
        self.connectivity = connectivity_monitor or ConnectivityMonitor(parent=self)
        self.interruption = interruption_guard or InterruptionGuard()

        self.asset_registry = CharacterAssetRegistry(
            base_sprite=paths.character_image,
            states_dir=paths.character_states_dir,
        )
        self.dialogue = LocalDialogueService(
            get_recent_keys=self.repository.get_recent_dialogue_keys,
            record_key=lambda msg: self.repository.record_dialogue_shown(
                message_key=msg.key,
                language=msg.language,
                personality=msg.personality,
                emotion=msg.emotion.value,
            ),
        )
        self.voice = voice_service or LocalVoiceService(
            enabled=settings.voice_enabled,
            volume=settings.voice_volume,
            rate=settings.voice_rate,
            voice_name=settings.voice_name,
            parent=self,
        )

        self.character_window = CharacterWindow(
            paths.character_image,
            scale=settings.character_scale,
            always_on_top=settings.character_always_on_top,
            saved_pos=(settings.character_pos_x, settings.character_pos_y),
        )
        self.character_window.set_personality_label(settings.personality_mode)

        self.animation = AnimationController(
            self.character_window,
            self.asset_registry,
            animation_enabled=settings.animation_enabled,
            reduced_motion=settings.reduced_motion,
            parent=self,
        )
        self.movement = DesktopMovementController(
            self.character_window,
            self.animation,
            can_auto_move=self._can_auto_move,
            movement_enabled=settings.movement_enabled,
            parent=self,
        )
        self.bubble = ConversationBubble()
        self.dashboard_window = DashboardWindow(
            icon=self.icon,
            character_image=paths.character_image,
        )
        self.tray = MayaKannanTray(self.icon, parent=self)
        self._settings_dialog: SettingsDialog | None = None
        self._preview_dialog: DeveloperPreviewDialog | None = None

        self._ui_refresh_timer = QTimer(self)
        self._ui_refresh_timer.setInterval(30_000)
        self._ui_refresh_timer.timeout.connect(self._refresh_dashboard_if_visible)

        self._power_filter = WindowsPowerEventFilter(on_wake=self.on_system_wake)
        self.app.installNativeEventFilter(self._power_filter)

        self._connect_signals()
        self.animation.pause()
        self.movement.pause()

    def _connect_signals(self) -> None:
        # Tray
        self.tray.open_requested.connect(self.open_companion)
        self.tray.talk_requested.connect(self.talk_to_maya)
        self.tray.hide_requested.connect(self.hide_companion)
        self.tray.settings_requested.connect(self.open_settings)
        self.tray.preview_requested.connect(self.open_preview)
        self.tray.exit_requested.connect(self.exit_app)

        # Character window
        self.character_window.position_changed.connect(self.repository.save_character_position)
        self.character_window.open_dashboard_requested.connect(self.open_companion)
        self.character_window.open_settings_requested.connect(self.open_settings)
        self.character_window.hide_requested.connect(self.hide_character)
        self.character_window.talk_requested.connect(self.talk_to_maya)
        self.character_window.motivate_requested.connect(
            lambda: self.show_dialogue_interaction("motivate", include_options=False, manual=True)
        )
        self.character_window.how_are_you_requested.connect(
            lambda: self.show_dialogue_interaction("how_are_you", include_options=False, manual=True)
        )
        self.character_window.quiet_requested.connect(self.set_quiet_for)
        self.character_window.personality_change_requested.connect(self.change_personality)
        self.character_window.return_default_requested.connect(self.return_character_to_default)
        self.character_window.preview_requested.connect(self.open_preview)
        self.character_window.moved.connect(self._on_character_moved)
        self.character_window.dragging_changed.connect(self._on_dragging_changed)

        # Movement persistence
        self.movement.position_committed.connect(self.repository.save_character_position)

        # Conversation bubble
        self.bubble.option_selected.connect(self._on_bubble_option_selected)
        self.bubble.dismissed.connect(
            lambda manual: self.interruption.mark_bubble_closed(dismissed_manually=manual)
        )

        # Dashboard
        self.dashboard_window.settings_requested.connect(self.open_settings)
        self.dashboard_window.toggle_character_requested.connect(self.toggle_character)
        self.dashboard_window.activate_now_requested.connect(self.activate_now)
        self.dashboard_window.talk_requested.connect(self.talk_to_maya)
        self.dashboard_window.preview_requested.connect(self.open_preview)
        self.dashboard_window.hide_to_tray_requested.connect(self._on_dashboard_minimized)
        self.dashboard_window.visibility_changed.connect(self._on_dashboard_visibility_changed)

        # Scheduler & connectivity
        self.scheduler.activated.connect(self._on_activated)
        self.scheduler.status_updated.connect(self._on_status_updated)
        self.connectivity.connectivity_changed.connect(self._on_connectivity_changed)
        self.connectivity.reconnected.connect(self._on_reconnected)

    def start(self, *, is_autostart: bool = False, open_preview: bool = False) -> None:
        """Start tray, connectivity monitoring, startup sync, and scheduler."""
        self.tray.show()
        self._sync_auto_startup()

        initial_eval = self.scheduler.start(is_startup=is_autostart)
        self._last_evaluation = initial_eval
        self.connectivity.start()
        self._ui_refresh_timer.start()
        self._refresh_dashboard()

        if not is_autostart:
            self._companion_active = True
            self.dashboard_window.show()
            self.dashboard_window.raise_()
            self.dashboard_window.activateWindow()
            self._sync_character_visibility()
            if open_preview:
                self.open_preview()
        else:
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

    def _can_auto_move(self) -> bool:
        settings = self.repository.get_settings()
        return self.interruption.can_auto_move(
            movement_enabled=settings.movement_enabled,
            silent_mode=settings.silent_mode,
            personality_mode=settings.personality_mode,
            character_visible=self.character_window.isVisible(),
            dashboard_or_settings_open=self._dashboard_open or self._settings_open,
            is_dragging=self.character_window.is_dragging(),
        )

    def _sync_character_visibility(self) -> None:
        """Never overlap Dashboard or Settings; pause animations/motion when hidden."""
        settings = self.repository.get_settings()
        should_show = (
            self._companion_active
            and settings.character_visible
            and not self._dashboard_open
            and not self._settings_open
        )
        if should_show:
            if not self.character_window.isVisible():
                self.character_window.show()
                self.character_window.raise_()
            self.animation.resume()
            self.movement.resume()
            if self.animation.current_state == CharacterState.IDLE:
                self.animation.set_state(CharacterState.IDLE)
        else:
            self.bubble.hide_bubble(manual=False, immediate=True)
            self.animation.pause()
            self.movement.pause()
            if self.character_window.isVisible():
                self.character_window.hide()

    def _on_dashboard_visibility_changed(self, visible: bool) -> None:
        self._dashboard_open = bool(visible)
        self._sync_character_visibility()

    def _on_settings_visibility_changed(self, visible: bool) -> None:
        self._settings_open = bool(visible)
        self._sync_character_visibility()

    def _on_dashboard_minimized(self) -> None:
        self._dashboard_open = False
        self._sync_character_visibility()
        self._refresh_dashboard()

    def _on_character_moved(self) -> None:
        if self.bubble.isVisible():
            self.bubble.reposition_to_anchor()

    def _on_dragging_changed(self, dragging: bool) -> None:
        if dragging:
            self.movement.stop_motion()

    def on_system_wake(self) -> None:
        logger.info("System wake detected; re-checking connectivity and schedule.")
        self.connectivity.check_async()
        self.scheduler.notify_wake()
        self._refresh_dashboard_if_visible()

    def _on_connectivity_changed(self, online: bool) -> None:
        self.scheduler.set_connectivity(online, is_reconnect=False)
        self._refresh_dashboard_if_visible()

    def _on_reconnected(self) -> None:
        logger.info("Wi-Fi/network reconnected; re-evaluating activation schedule.")
        self.scheduler.set_connectivity(True, is_reconnect=True)
        self._refresh_dashboard_if_visible()

    def _on_status_updated(self, result: EvaluationResult) -> None:
        self._last_evaluation = result
        self._refresh_dashboard_if_visible()

    def _on_activated(self, reason: str, show_welcome: bool) -> None:
        self._companion_active = True
        settings = self.repository.get_settings()

        if show_welcome:
            self.dashboard_window.show()
            self.dashboard_window.raise_()
            self.dashboard_window.activateWindow()
            if reason != "manual":
                self.tray.notify(
                    f"Hey {settings.user_display_name}!",
                    "MayaKannan is here for your daily check-in.",
                )
        self._sync_character_visibility()
        self._refresh_dashboard()

    def activate_now(self) -> None:
        """Manually trigger companion activation."""
        self._companion_active = True
        self.scheduler.trigger_manual()

    def open_companion(self) -> None:
        """Open the dashboard (floating character auto-hides while dashboard is open)."""
        self._companion_active = True
        self.dashboard_window.show()
        self.dashboard_window.raise_()
        self.dashboard_window.activateWindow()
        self._sync_character_visibility()
        self._refresh_dashboard()

    def hide_companion(self) -> None:
        """Hide dashboard, floating character, and bubble silently to the system tray."""
        self.voice.stop()
        self.bubble.hide_bubble(manual=False, immediate=True)
        self.dashboard_window.hide()
        self.character_window.hide()
        self.animation.pause()
        self.movement.pause()

    def hide_character(self) -> None:
        self.voice.stop()
        self.repository.update_settings(character_visible=False)
        self._sync_character_visibility()
        self._refresh_dashboard()

    def toggle_character(self) -> None:
        settings = self.repository.get_settings()
        new_visible = not settings.character_visible
        self.repository.update_settings(character_visible=new_visible)
        self._sync_character_visibility()
        self._refresh_dashboard()

    def return_character_to_default(self) -> None:
        self.repository.reset_character_position()
        self.movement.return_to_default(animate=self.character_window.isVisible())

    def set_quiet_for(self, seconds: int) -> None:
        self.interruption.set_quiet_for(seconds)
        self.voice.stop()
        self.movement.stop_motion()
        settings = self.repository.get_settings()
        msg = self.dialogue.select_message(
            category="quiet_ack",
            display_name=settings.user_display_name,
            personality=settings.personality_mode,
            language=settings.preferred_language,
        )
        self._display_bubble(msg, settings, speak=False)

    def change_personality(self, mode: str) -> None:
        try:
            updated = self.repository.update_settings(personality_mode=mode)
        except ValueError:
            return
        self.character_window.set_personality_label(updated.personality_mode)
        if updated.personality_mode == "silent_focus":
            self.movement.stop_motion()
            self.voice.stop()
            self.bubble.hide_bubble(manual=False, immediate=True)
        else:
            self.show_dialogue_interaction("greeting", include_options=False, manual=True)
        self._refresh_dashboard_if_visible()

    def talk_to_maya(self) -> None:
        """Manually bring Maya forward (minimizing dashboard if open) and chat."""
        self._companion_active = True
        settings = self.repository.get_settings()
        if not settings.character_visible:
            self.repository.update_settings(character_visible=True)
        if self._dashboard_open:
            self.dashboard_window.hide()
        if self._settings_open and self._settings_dialog is not None:
            self._settings_dialog.hide()
        self._sync_character_visibility()
        self.show_dialogue_interaction("checkin", include_options=True, manual=True)

    def show_dialogue_interaction(
        self,
        category: str,
        *,
        include_options: bool = False,
        manual: bool = False,
        personality_override: str | None = None,
        language_override: str | None = None,
    ) -> bool:
        """Select a varied message, animate Maya, show bubble, and optionally speak."""
        settings = self.repository.get_settings()
        personality = personality_override or settings.personality_mode
        language = language_override or settings.preferred_language

        if not self.interruption.can_show_bubble(
            manual=manual,
            silent_mode=settings.silent_mode,
            personality_mode=personality,
        ):
            return False

        tz = resolve_timezone(settings.timezone)
        local_hour = self.clock.now(tz).hour
        msg = self.dialogue.select_message(
            category=category,
            display_name=settings.user_display_name,
            personality=personality,
            language=language,
            hour=local_hour,
            include_options=include_options,
        )
        self._display_bubble(msg, settings, speak=settings.voice_enabled)
        return True

    def _display_bubble(self, msg, settings, *, speak: bool) -> None:
        if not self.character_window.isVisible():
            self._companion_active = True
            self._sync_character_visibility()
        if not self.character_window.isVisible():
            return

        self.animation.set_state(msg.emotion)
        mode_tag = PERSONALITY_LABELS.get(msg.personality, "MayaKannan")
        self.interruption.mark_bubble_shown()
        self.bubble.show_message(
            msg,
            anchor_widget=self.character_window,
            duration_seconds=settings.bubble_duration_seconds,
            reduced_motion=settings.reduced_motion,
            header_tag=f"Maya · {mode_tag}",
        )
        if speak:
            self.voice.speak(msg.text)

    def _on_bubble_option_selected(self, option_id: str) -> None:
        settings = self.repository.get_settings()
        reply = self.dialogue.response_for_option(
            option_id,
            display_name=settings.user_display_name,
            personality=settings.personality_mode,
            language=settings.preferred_language,
        )
        if option_id == "later":
            self.interruption.set_quiet_for(20 * 60)
        self._display_bubble(reply, settings, speak=settings.voice_enabled)

    def open_settings(self) -> None:
        if self._settings_dialog is not None and self._settings_dialog.isVisible():
            self._settings_dialog.raise_()
            self._settings_dialog.activateWindow()
            return

        settings = self.repository.get_settings()
        dialog = SettingsDialog(
            settings,
            available_voices=self.voice.available_voices(),
            malayalam_voice_available=self.voice.has_malayalam_voice(),
            icon=self.icon,
            parent=self.dashboard_window if self.dashboard_window.isVisible() else None,
        )
        dialog.settings_saved.connect(self.apply_settings)
        dialog.reset_position_requested.connect(self.return_character_to_default)
        dialog.stop_speaking_requested.connect(self.voice.stop)
        dialog.visibility_changed.connect(self._on_settings_visibility_changed)
        dialog.finished.connect(self._clear_settings_dialog)
        self._settings_dialog = dialog
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def _clear_settings_dialog(self) -> None:
        self._settings_dialog = None
        self._settings_open = False
        self._sync_character_visibility()

    def open_preview(self) -> None:
        if self._preview_dialog is not None and self._preview_dialog.isVisible():
            self._preview_dialog.raise_()
            self._preview_dialog.activateWindow()
            return

        settings = self.repository.get_settings()
        dialog = DeveloperPreviewDialog(
            self.asset_registry,
            reduced_motion=settings.reduced_motion,
            malayalam_voice_available=self.voice.has_malayalam_voice(),
            icon=self.icon,
        )
        dialog.preview_state_requested.connect(self._on_preview_state)
        dialog.preview_bubble_requested.connect(self._on_preview_bubble)
        dialog.preview_movement_requested.connect(self._on_preview_walk)
        dialog.preview_return_default_requested.connect(self.return_character_to_default)
        dialog.preview_voice_requested.connect(self._on_preview_voice)
        dialog.reduced_motion_toggled.connect(
            lambda val: self.apply_settings({"reduced_motion": bool(val)})
        )
        dialog.toggle_dashboard_requested.connect(self._on_preview_toggle_dashboard)
        dialog.finished.connect(lambda _r: setattr(self, "_preview_dialog", None))
        self._preview_dialog = dialog
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def _ensure_character_for_preview(self) -> None:
        self._companion_active = True
        if self._dashboard_open:
            self.dashboard_window.hide()
        if self._settings_open and self._settings_dialog is not None:
            self._settings_dialog.hide()
        if not self.repository.get_settings().character_visible:
            self.repository.update_settings(character_visible=True)
        self._sync_character_visibility()

    def _on_preview_state(self, state_value: str) -> None:
        self._ensure_character_for_preview()
        self.animation.set_state(state_value)

    def _on_preview_bubble(self, category: str, personality: str, language: str) -> None:
        self._ensure_character_for_preview()
        self.show_dialogue_interaction(
            category,
            include_options=(category == "checkin"),
            manual=True,
            personality_override=personality,
            language_override=language,
        )

    def _on_preview_walk(self) -> None:
        self._ensure_character_for_preview()
        self.movement.preview_hop_walk()

    def _on_preview_voice(self, personality: str, language: str) -> None:
        settings = self.repository.get_settings()
        msg = self.dialogue.select_message(
            category="greeting",
            display_name=settings.user_display_name,
            personality=personality,
            language=language,
            record=False,
        )
        spoken = self.voice.speak(msg.text, force=True)
        if not spoken:
            self._ensure_character_for_preview()
            self._display_bubble(msg, settings, speak=False)

    def _on_preview_toggle_dashboard(self) -> None:
        if self.dashboard_window.isVisible():
            self.dashboard_window.hide()
        else:
            self.dashboard_window.show()
            self.dashboard_window.raise_()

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
        self.character_window.set_personality_label(updated.personality_mode)
        self.animation.configure(
            animation_enabled=updated.animation_enabled,
            reduced_motion=updated.reduced_motion,
        )
        self.movement.set_enabled(updated.movement_enabled)
        self.voice.configure(
            enabled=updated.voice_enabled,
            volume=updated.voice_volume,
            rate=updated.voice_rate,
            voice_name=updated.voice_name,
        )
        if updated.silent_mode or updated.personality_mode == "silent_focus":
            self.bubble.hide_bubble(manual=False, immediate=True)
            self.movement.stop_motion()

        self._sync_character_visibility()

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
        """Cleanly stop timers, animations, speech, monitors, and native filters."""
        self._ui_refresh_timer.stop()
        self.scheduler.stop()
        self.connectivity.stop()
        self.animation.stop()
        self.movement.pause()
        self.voice.stop()
        self.bubble.hide_bubble(manual=False, immediate=True)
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
    open_preview = "--preview" in args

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
    controller.start(is_autostart=is_autostart, open_preview=open_preview)

    try:
        exit_code = app.exec()
    finally:
        controller.shutdown()
        guard.release()
        db.dispose()

    return exit_code
