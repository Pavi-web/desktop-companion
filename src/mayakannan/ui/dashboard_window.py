"""Basic pastel dashboard window with personalized greeting for Pavi."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCloseEvent, QIcon, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from mayakannan.core.scheduler import EvaluationResult
from mayakannan.db.repository import SettingsSnapshot


def greeting_for_hour(hour: int, display_name: str = "Pavi") -> str:
    """Return a warm, time-aware greeting addressed to the user."""
    if 5 <= hour < 12:
        return f"Good morning, {display_name}"
    if 12 <= hour < 17:
        return f"Good afternoon, {display_name}"
    if 17 <= hour < 22:
        return f"Good evening, {display_name}"
    return f"Hey {display_name}, winding down?"


class DashboardWindow(QMainWindow):
    """Main MayaKannan Phase 1 greeting dashboard."""

    settings_requested = Signal()
    toggle_character_requested = Signal()
    activate_now_requested = Signal()
    talk_requested = Signal()
    preview_requested = Signal()
    hide_to_tray_requested = Signal()
    visibility_changed = Signal(bool)

    def __init__(
        self,
        *,
        icon: QIcon,
        character_image: Path,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("MayaKannan")
        self.setWindowIcon(icon)
        self.setMinimumSize(620, 440)
        self.resize(680, 470)

        self._character_image = character_image
        self._build_ui()

    def _build_ui(self) -> None:
        central = QWidget(self)
        root = QVBoxLayout(central)
        root.setContentsMargins(24, 24, 24, 22)
        root.setSpacing(18)

        # Hero greeting card
        hero = QFrame(central)
        hero.setObjectName("HeroCard")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(22, 18, 22, 18)
        hero_layout.setSpacing(18)

        text_col = QVBoxLayout()
        text_col.setSpacing(8)

        badge_row = QHBoxLayout()
        badge_row.setSpacing(8)
        self.connectivity_pill = QLabel("Checking network...")
        self.connectivity_pill.setObjectName("StatusPillLavender")
        self.mode_pill = QLabel("Offline-first")
        self.mode_pill.setObjectName("StatusPillLavender")
        badge_row.addWidget(self.connectivity_pill)
        badge_row.addWidget(self.mode_pill)
        badge_row.addStretch()

        self.greeting_label = QLabel("Good evening, Pavi")
        self.greeting_label.setObjectName("TitleLabel")
        self.greeting_label.setWordWrap(True)

        self.subtitle_label = QLabel(
            "MayaKannan is here beside you to help you stay consistent with your "
            "vision board, goals, productivity, and happiness."
        )
        self.subtitle_label.setObjectName("SubtitleLabel")
        self.subtitle_label.setWordWrap(True)

        self.date_label = QLabel("")
        self.date_label.setObjectName("MutedLabel")

        text_col.addLayout(badge_row)
        text_col.addWidget(self.greeting_label)
        text_col.addWidget(self.subtitle_label)
        text_col.addStretch()
        text_col.addWidget(self.date_label)

        self.avatar_label = QLabel(hero)
        self.avatar_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.avatar_label.setFixedSize(128, 150)
        self.avatar_label.setStyleSheet("background: transparent;")
        pix = QPixmap(str(self._character_image))
        if not pix.isNull():
            self.avatar_label.setPixmap(
                pix.scaled(
                    124,
                    146,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        else:
            self.avatar_label.setText("MK")

        hero_layout.addLayout(text_col, stretch=1)
        hero_layout.addWidget(self.avatar_label)
        root.addWidget(hero)

        # Status cards row
        cards_row = QHBoxLayout()
        cards_row.setSpacing(14)

        self.schedule_card = QFrame(central)
        self.schedule_card.setObjectName("PastelCard")
        s_layout = QVBoxLayout(self.schedule_card)
        s_layout.setContentsMargins(16, 14, 16, 14)
        s_layout.setSpacing(6)
        s_title = QLabel("Activation Schedule")
        s_title.setObjectName("SectionTitle")
        self.schedule_value = QLabel("Mon-Fri 18:00 · Sat-Sun 09:00")
        self.schedule_value.setObjectName("CardValue")
        self.schedule_value.setWordWrap(True)
        self.timezone_label = QLabel("Timezone: Asia/Kolkata")
        self.timezone_label.setObjectName("MutedLabel")
        s_layout.addWidget(s_title)
        s_layout.addWidget(self.schedule_value)
        s_layout.addWidget(self.timezone_label)

        self.status_card = QFrame(central)
        self.status_card.setObjectName("PastelCard")
        a_layout = QVBoxLayout(self.status_card)
        a_layout.setContentsMargins(16, 14, 16, 14)
        a_layout.setSpacing(6)
        a_title = QLabel("Companion Status")
        a_title.setObjectName("SectionTitle")
        self.next_activation_label = QLabel("Ready whenever you are")
        self.next_activation_label.setObjectName("CardValue")
        self.next_activation_label.setWordWrap(True)
        self.last_reason_label = QLabel("Phase 1 · Core Foundation")
        self.last_reason_label.setObjectName("MutedLabel")
        a_layout.addWidget(a_title)
        a_layout.addWidget(self.next_activation_label)
        a_layout.addWidget(self.last_reason_label)

        cards_row.addWidget(self.schedule_card, stretch=1)
        cards_row.addWidget(self.status_card, stretch=1)
        root.addLayout(cards_row)

        # Gentle footer note banner
        banner = QFrame(central)
        banner.setObjectName("SoftBanner")
        b_layout = QHBoxLayout(banner)
        b_layout.setContentsMargins(14, 10, 14, 10)
        banner_text = QLabel(
            "Tip: Drag MayaKannan anywhere on your desktop, or double-click the sprite to return here."
        )
        banner_text.setObjectName("MutedLabel")
        banner_text.setWordWrap(True)
        b_layout.addWidget(banner_text)
        root.addWidget(banner)

        root.addStretch()

        # Action bar
        actions = QHBoxLayout()
        actions.setSpacing(10)

        self.toggle_char_btn = QPushButton("Hide Character")
        self.toggle_char_btn.setObjectName("SecondaryPinkButton")
        self.toggle_char_btn.clicked.connect(self.toggle_character_requested.emit)

        self.talk_btn = QPushButton("Talk to Maya")
        self.talk_btn.clicked.connect(self.talk_requested.emit)

        self.activate_btn = QPushButton("Activate Now")
        self.activate_btn.clicked.connect(self.activate_now_requested.emit)

        self.preview_btn = QPushButton("Preview")
        self.preview_btn.setToolTip("Open Developer Preview panel (Phase 2)")
        self.preview_btn.clicked.connect(self.preview_requested.emit)

        self.settings_btn = QPushButton("Settings")
        self.settings_btn.setObjectName("PrimaryButton")
        self.settings_btn.clicked.connect(self.settings_requested.emit)

        self.tray_btn = QPushButton("Minimize to Tray")
        self.tray_btn.clicked.connect(self._on_minimize_to_tray_clicked)

        actions.addWidget(self.toggle_char_btn)
        actions.addWidget(self.talk_btn)
        actions.addWidget(self.activate_btn)
        actions.addWidget(self.preview_btn)
        actions.addStretch()
        actions.addWidget(self.tray_btn)
        actions.addWidget(self.settings_btn)
        root.addLayout(actions)

        self.setCentralWidget(central)

    def refresh(
        self,
        *,
        settings: SettingsSnapshot,
        local_now: datetime,
        online: bool,
        character_visible: bool,
        evaluation: EvaluationResult | None = None,
        last_reason: str | None = None,
    ) -> None:
        """Update dashboard labels with live state."""
        self.greeting_label.setText(greeting_for_hour(local_now.hour, settings.user_display_name))
        self.date_label.setText(local_now.strftime("%A, %d %B %Y · %I:%M %p %Z"))

        self.schedule_value.setText(
            f"Mon–Fri {settings.weekday_activation_time} · Sat–Sun {settings.weekend_activation_time}"
        )
        self.timezone_label.setText(f"Timezone: {settings.timezone}")

        if online:
            self.connectivity_pill.setText("Online")
            self.connectivity_pill.setObjectName("StatusPillOnline")
        else:
            self.connectivity_pill.setText("Offline")
            self.connectivity_pill.setObjectName("StatusPillOffline")
        self.connectivity_pill.style().unpolish(self.connectivity_pill)
        self.connectivity_pill.style().polish(self.connectivity_pill)

        if evaluation is not None:
            next_str = evaluation.next_activation_at.strftime("%a %I:%M %p")
            if evaluation.waiting_for_connectivity:
                self.next_activation_label.setText("Waiting for connectivity...")
            else:
                self.next_activation_label.setText(f"Next: {next_str}")

        if last_reason:
            readable = last_reason.replace("_", " ").capitalize()
            self.last_reason_label.setText(f"Last activation: {readable}")
        else:
            self.last_reason_label.setText("Phase 1 · Core Foundation")

        self.toggle_char_btn.setText("Hide Character" if character_visible else "Show Character")

    def showEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().showEvent(event)
        self.visibility_changed.emit(True)

    def hideEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().hideEvent(event)
        self.visibility_changed.emit(False)

    def _on_minimize_to_tray_clicked(self) -> None:
        self.hide()
        self.hide_to_tray_requested.emit()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt override
        # Closing the dashboard minimizes silently to the system tray.
        event.ignore()
        self.hide()
        self.hide_to_tray_requested.emit()
