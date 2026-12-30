"""System tray icon and context menu for MayaKannan."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon


class MayaKannanTray(QObject):
    """Manages the system tray icon with Open, Hide, Settings, and Exit options."""

    open_requested = Signal()
    hide_requested = Signal()
    settings_requested = Signal()
    talk_requested = Signal()
    preview_requested = Signal()
    exit_requested = Signal()

    def __init__(self, icon: QIcon, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip("MayaKannan — Your personal companion, Pavi")

        self.menu = QMenu()
        self.open_action = QAction("Open", self.menu)
        self.talk_action = QAction("Talk to Maya", self.menu)
        self.hide_action = QAction("Hide", self.menu)
        self.settings_action = QAction("Settings", self.menu)
        self.preview_action = QAction("Developer Preview...", self.menu)
        self.exit_action = QAction("Exit", self.menu)

        self.open_action.triggered.connect(self.open_requested.emit)
        self.talk_action.triggered.connect(self.talk_requested.emit)
        self.hide_action.triggered.connect(self.hide_requested.emit)
        self.settings_action.triggered.connect(self.settings_requested.emit)
        self.preview_action.triggered.connect(self.preview_requested.emit)
        self.exit_action.triggered.connect(self.exit_requested.emit)

        self.menu.addAction(self.open_action)
        self.menu.addAction(self.talk_action)
        self.menu.addAction(self.hide_action)
        self.menu.addSeparator()
        self.menu.addAction(self.settings_action)
        self.menu.addAction(self.preview_action)
        self.menu.addSeparator()
        self.menu.addAction(self.exit_action)

        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self._on_activated)

    def show(self) -> None:
        self.tray.show()

    def hide(self) -> None:
        self.tray.hide()

    def notify(self, title: str, message: str, duration_ms: int = 4500) -> None:
        if self.tray.isVisible() and QSystemTrayIcon.supportsMessages():
            self.tray.showMessage(title, message, QSystemTrayIcon.MessageIcon.Information, duration_ms)

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.open_requested.emit()
