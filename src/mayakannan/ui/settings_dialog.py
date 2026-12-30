"""Persistent settings and activation schedule customization dialog."""

from __future__ import annotations

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from PySide6.QtCore import QTime, Signal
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
    QSpinBox,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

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
    """Modal/non-modal dialog for editing persistent MayaKannan settings."""

    settings_saved = Signal(dict)

    def __init__(
        self,
        settings: SettingsSnapshot,
        *,
        icon: QIcon | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("MayaKannan Settings")
        if icon is not None:
            self.setWindowIcon(icon)
        self.setMinimumWidth(460)
        self._build_ui(settings)

    def _build_ui(self, settings: SettingsSnapshot) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        heading = QLabel("Personalize MayaKannan")
        heading.setObjectName("TitleLabel")
        subtitle = QLabel("All changes are stored locally in SQLite and take effect immediately.")
        subtitle.setObjectName("MutedLabel")
        root.addWidget(heading)
        root.addWidget(subtitle)

        # Profile group
        profile_box = QGroupBox("Profile", self)
        profile_form = QFormLayout(profile_box)
        profile_form.setSpacing(10)

        self.full_name_edit = QLineEdit(settings.user_full_name)
        self.display_name_edit = QLineEdit(settings.user_display_name)
        profile_form.addRow("Full name:", self.full_name_edit)
        profile_form.addRow("Address me as:", self.display_name_edit)
        root.addWidget(profile_box)

        # Schedule group
        schedule_box = QGroupBox("Activation Schedule", self)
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

        schedule_form.addRow("Timezone:", self.timezone_combo)
        schedule_form.addRow("Mon–Fri after:", self.weekday_time_edit)
        schedule_form.addRow("Sat–Sun after:", self.weekend_time_edit)
        schedule_form.addRow("", self.offline_fallback_chk)
        schedule_form.addRow("Offline fallback delay:", self.offline_delay_spin)
        root.addWidget(schedule_box)

        # Desktop & Startup group
        desktop_box = QGroupBox("Desktop Companion && Startup", self)
        desktop_form = QFormLayout(desktop_box)
        desktop_form.setSpacing(10)

        self.auto_startup_chk = QCheckBox("Start automatically when Windows starts my session")
        self.auto_startup_chk.setChecked(settings.auto_startup_enabled)

        self.char_visible_chk = QCheckBox("Show desktop character when active")
        self.char_visible_chk.setChecked(settings.character_visible)

        self.always_on_top_chk = QCheckBox("Keep character above other windows")
        self.always_on_top_chk.setChecked(settings.character_always_on_top)

        self.scale_spin = QDoubleSpinBox()
        self.scale_spin.setRange(0.5, 2.0)
        self.scale_spin.setSingleStep(0.1)
        self.scale_spin.setDecimals(1)
        self.scale_spin.setValue(settings.character_scale)

        desktop_form.addRow("", self.auto_startup_chk)
        desktop_form.addRow("", self.char_visible_chk)
        desktop_form.addRow("", self.always_on_top_chk)
        desktop_form.addRow("Character scale:", self.scale_spin)
        root.addWidget(desktop_box)

        # Buttons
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
