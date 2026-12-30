"""Persistent tabbed settings dialog for MayaKannan (Phase 1 & Phase 2)."""

from __future__ import annotations

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from PySide6.QtCore import Qt, QTime, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSlider,
    QSpinBox,
    QTabWidget,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from mayakannan.core.dialogue import LANGUAGE_LABELS, PERSONALITY_LABELS
from mayakannan.db.repository import SettingsSnapshot

_COMMON_TIMEZONES = (
    "Asia/Kolkata",
    "UTC",
    "Asia/Dubai",
    "Asia/Singapore",
    "Europe/London",
    "America/New_York",
    "America/Los_Angeles",
)


def _str_to_qtime(hhmm: str) -> QTime:
    try:
        hour_s, minute_s = hhmm.strip().split(":")
        t = QTime(int(hour_s), int(minute_s))
        if t.isValid():
            return t
    except ValueError:
        pass
    return QTime(18, 0)


class SettingsDialog(QDialog):
    """Unified settings dialog covering Profile, Schedule, Character, Personality & Voice."""

    settings_saved = Signal(dict)
    reset_position_requested = Signal()
    stop_speaking_requested = Signal()
    visibility_changed = Signal(bool)

    def __init__(
        self,
        settings: SettingsSnapshot,
        *,
        available_voices: list[tuple[str, str]] | None = None,
        malayalam_voice_available: bool = False,
        icon: QIcon | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("MayaKannan Settings")
        if icon is not None:
            self.setWindowIcon(icon)
        self.setMinimumWidth(500)
        self._available_voices = available_voices or []
        self._malayalam_voice_available = malayalam_voice_available
        self._build_ui(settings)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.visibility_changed.emit(True)

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        self.visibility_changed.emit(False)

    def _build_ui(self, settings: SettingsSnapshot) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        heading = QLabel("Personalize MayaKannan")
        heading.setObjectName("TitleLabel")
        subtitle = QLabel("All settings are stored locally in SQLite and applied immediately.")
        subtitle.setObjectName("MutedLabel")
        root.addWidget(heading)
        root.addWidget(subtitle)

        tabs = QTabWidget(self)
        tabs.addTab(self._build_general_tab(settings), "Schedule")
        tabs.addTab(self._build_character_tab(settings), "Character")
        tabs.addTab(self._build_personality_tab(settings), "Personality")
        tabs.addTab(self._build_voice_tab(settings), "Voice")
        root.addWidget(tabs)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        self.save_btn = QPushButton("Save Settings")
        self.save_btn.setObjectName("PrimaryButton")
        self.save_btn.clicked.connect(self._on_save)
        btn_row.addWidget(self.cancel_btn)
        btn_row.addWidget(self.save_btn)
        root.addLayout(btn_row)

    def _build_general_tab(self, settings: SettingsSnapshot) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        profile_box = QGroupBox("Profile", page)
        profile_form = QFormLayout(profile_box)
        profile_form.setSpacing(10)
        self.full_name_edit = QLineEdit(settings.user_full_name)
        self.display_name_edit = QLineEdit(settings.user_display_name)
        profile_form.addRow("Full name:", self.full_name_edit)
        profile_form.addRow("Address me as:", self.display_name_edit)
        layout.addWidget(profile_box)

        schedule_box = QGroupBox("Activation Schedule", page)
        schedule_form = QFormLayout(schedule_box)
        schedule_form.setSpacing(10)

        self.timezone_combo = QComboBox()
        self.timezone_combo.setEditable(True)
        self.timezone_combo.addItems(_COMMON_TIMEZONES)
        idx = self.timezone_combo.findText(settings.timezone)
        if idx >= 0:
            self.timezone_combo.setCurrentIndex(idx)
        else:
            self.timezone_combo.setCurrentText(settings.timezone)

        self.weekday_time_edit = QTimeEdit(_str_to_qtime(settings.weekday_activation_time))
        self.weekday_time_edit.setDisplayFormat("HH:mm")

        self.weekend_time_edit = QTimeEdit(_str_to_qtime(settings.weekend_activation_time))
        self.weekend_time_edit.setDisplayFormat("HH:mm")

        self.offline_fallback_chk = QCheckBox("Activate offline if no internet is detected")
        self.offline_fallback_chk.setChecked(settings.offline_fallback_enabled)

        self.offline_delay_spin = QSpinBox()
        self.offline_delay_spin.setRange(0, 300)
        self.offline_delay_spin.setSuffix(" s")
        self.offline_delay_spin.setValue(settings.offline_fallback_delay_seconds)
        self.offline_delay_spin.setEnabled(settings.offline_fallback_enabled)
        self.offline_fallback_chk.toggled.connect(self.offline_delay_spin.setEnabled)

        self.auto_startup_chk = QCheckBox("Start automatically when Windows starts my session")
        self.auto_startup_chk.setChecked(settings.auto_startup_enabled)

        schedule_form.addRow("Timezone:", self.timezone_combo)
        schedule_form.addRow("Mon–Fri after:", self.weekday_time_edit)
        schedule_form.addRow("Sat–Sun after:", self.weekend_time_edit)
        schedule_form.addRow("", self.offline_fallback_chk)
        schedule_form.addRow("Offline fallback delay:", self.offline_delay_spin)
        schedule_form.addRow("", self.auto_startup_chk)
        layout.addWidget(schedule_box)
        layout.addStretch()
        return page

    def _build_character_tab(self, settings: SettingsSnapshot) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        box = QGroupBox("Desktop Companion && Motion", page)
        form = QFormLayout(box)
        form.setSpacing(10)

        self.char_visible_chk = QCheckBox("Show desktop character when active")
        self.char_visible_chk.setChecked(settings.character_visible)

        self.always_on_top_chk = QCheckBox("Keep character above other windows")
        self.always_on_top_chk.setChecked(settings.character_always_on_top)

        self.scale_spin = QDoubleSpinBox()
        self.scale_spin.setRange(0.5, 2.0)
        self.scale_spin.setSingleStep(0.1)
        self.scale_spin.setDecimals(1)
        self.scale_spin.setValue(settings.character_scale)

        self.movement_enabled_chk = QCheckBox("Allow occasional gentle desktop movement")
        self.movement_enabled_chk.setChecked(settings.movement_enabled)

        self.animation_enabled_chk = QCheckBox("Enable character animations")
        self.animation_enabled_chk.setChecked(settings.animation_enabled)

        self.reduced_motion_chk = QCheckBox("Reduced-motion mode (minimal gentle movement)")
        self.reduced_motion_chk.setChecked(settings.reduced_motion)

        self.reset_pos_btn = QPushButton("Return to Default Position (Bottom-Right)")
        self.reset_pos_btn.clicked.connect(self.reset_position_requested.emit)

        form.addRow("", self.char_visible_chk)
        form.addRow("", self.always_on_top_chk)
        form.addRow("Character scale:", self.scale_spin)
        form.addRow("", self.movement_enabled_chk)
        form.addRow("", self.animation_enabled_chk)
        form.addRow("", self.reduced_motion_chk)
        form.addRow("Default position:", self.reset_pos_btn)

        layout.addWidget(box)
        tip = QLabel(
            "Maya hides automatically whenever the Dashboard or Settings window is open "
            "so she never blocks your controls."
        )
        tip.setObjectName("MutedLabel")
        tip.setWordWrap(True)
        layout.addWidget(tip)
        layout.addStretch()
        return page

    def _build_personality_tab(self, settings: SettingsSnapshot) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        box = QGroupBox("Personality && Conversation", page)
        form = QFormLayout(box)
        form.setSpacing(10)

        self.personality_combo = QComboBox()
        for key, label in PERSONALITY_LABELS.items():
            self.personality_combo.addItem(label, key)
        p_idx = self.personality_combo.findData(settings.personality_mode)
        if p_idx >= 0:
            self.personality_combo.setCurrentIndex(p_idx)

        self.language_combo = QComboBox()
        for key, label in LANGUAGE_LABELS.items():
            self.language_combo.addItem(label, key)
        l_idx = self.language_combo.findData(settings.preferred_language)
        if l_idx >= 0:
            self.language_combo.setCurrentIndex(l_idx)

        self.bubble_duration_spin = QSpinBox()
        self.bubble_duration_spin.setRange(3, 60)
        self.bubble_duration_spin.setSuffix(" s")
        self.bubble_duration_spin.setValue(settings.bubble_duration_seconds)

        self.silent_mode_chk = QCheckBox("Silent mode (suppress automatic bubbles & movement)")
        self.silent_mode_chk.setChecked(settings.silent_mode)

        form.addRow("Personality mode:", self.personality_combo)
        form.addRow("Preferred language:", self.language_combo)
        form.addRow("Bubble duration:", self.bubble_duration_spin)
        form.addRow("", self.silent_mode_chk)

        layout.addWidget(box)
        layout.addStretch()
        return page

    def _build_voice_tab(self, settings: SettingsSnapshot) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        box = QGroupBox("Local Text-to-Speech (Optional)", page)
        form = QFormLayout(box)
        form.setSpacing(10)

        self.voice_enabled_chk = QCheckBox("Enable voice output (disabled by default)")
        self.voice_enabled_chk.setChecked(settings.voice_enabled)

        self.voice_combo = QComboBox()
        self.voice_combo.addItem("System Default", None)
        for v_name, locale in self._available_voices:
            self.voice_combo.addItem(f"{v_name} ({locale})", v_name)
        if settings.voice_name:
            v_idx = self.voice_combo.findData(settings.voice_name)
            if v_idx >= 0:
                self.voice_combo.setCurrentIndex(v_idx)

        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(int(round(settings.voice_volume * 100)))

        self.rate_slider = QSlider(Qt.Orientation.Horizontal)
        self.rate_slider.setRange(-100, 100)
        self.rate_slider.setValue(int(round(settings.voice_rate * 100)))

        self.stop_voice_btn = QPushButton("Stop Speaking")
        self.stop_voice_btn.clicked.connect(self.stop_speaking_requested.emit)

        def _sync_voice_controls(enabled: bool) -> None:
            self.voice_combo.setEnabled(enabled)
            self.volume_slider.setEnabled(enabled)
            self.rate_slider.setEnabled(enabled)

        _sync_voice_controls(settings.voice_enabled)
        self.voice_enabled_chk.toggled.connect(_sync_voice_controls)

        form.addRow("", self.voice_enabled_chk)
        form.addRow("System voice:", self.voice_combo)
        form.addRow("Volume:", self.volume_slider)
        form.addRow("Speech rate:", self.rate_slider)
        form.addRow("", self.stop_voice_btn)
        layout.addWidget(box)

        ml_note = (
            "Malayalam voice installed and available."
            if self._malayalam_voice_available
            else "Note: No Malayalam voice is installed on this Windows system. "
            "Malayalam messages will use text-only fallback honestly."
        )
        note_lbl = QLabel(ml_note)
        note_lbl.setObjectName("MutedLabel")
        note_lbl.setWordWrap(True)
        layout.addWidget(note_lbl)
        layout.addStretch()
        return page

    def collect_changes(self) -> dict[str, object]:
        """Collect validated field values as a dictionary for Repository.update_settings."""
        display_name = self.display_name_edit.text().strip() or "Pavi"
        full_name = self.full_name_edit.text().strip() or "Pavithra"
        tz_name = self.timezone_combo.currentText().strip() or "Asia/Kolkata"
        return {
            "user_full_name": full_name,
            "user_display_name": display_name,
            "timezone": tz_name,
            "weekday_activation_time": self.weekday_time_edit.time().toString("HH:mm"),
            "weekend_activation_time": self.weekend_time_edit.time().toString("HH:mm"),
            "offline_fallback_enabled": self.offline_fallback_chk.isChecked(),
            "offline_fallback_delay_seconds": self.offline_delay_spin.value(),
            "auto_startup_enabled": self.auto_startup_chk.isChecked(),
            "character_visible": self.char_visible_chk.isChecked(),
            "character_always_on_top": self.always_on_top_chk.isChecked(),
            "character_scale": round(self.scale_spin.value(), 2),
            "movement_enabled": self.movement_enabled_chk.isChecked(),
            "animation_enabled": self.animation_enabled_chk.isChecked(),
            "reduced_motion": self.reduced_motion_chk.isChecked(),
            "personality_mode": self.personality_combo.currentData(),
            "preferred_language": self.language_combo.currentData(),
            "bubble_duration_seconds": self.bubble_duration_spin.value(),
            "silent_mode": self.silent_mode_chk.isChecked(),
            "voice_enabled": self.voice_enabled_chk.isChecked(),
            "voice_name": self.voice_combo.currentData(),
            "voice_volume": round(self.volume_slider.value() / 100.0, 2),
            "voice_rate": round(self.rate_slider.value() / 100.0, 2),
        }

    def _on_save(self) -> None:
        changes = self.collect_changes()
        tz_name = str(changes["timezone"])
        try:
            ZoneInfo(tz_name)
        except (ZoneInfoNotFoundError, KeyError, ValueError):
            QMessageBox.warning(
                self,
                "Invalid Timezone",
                f"'{tz_name}' is not a valid IANA timezone name.\n"
                "Please choose one from the list (e.g. Asia/Kolkata).",
            )
            return
        self.settings_saved.emit(changes)
        self.accept()
