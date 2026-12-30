"""pytest-qt tests for personalized dashboard greeting and settings dialog."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from PySide6.QtGui import QIcon

from mayakannan.config import get_app_paths
from mayakannan.db import Repository
from mayakannan.ui.dashboard_window import DashboardWindow, greeting_for_hour
from mayakannan.ui.settings_dialog import SettingsDialog

IST = ZoneInfo("Asia/Kolkata")


def test_dashboard_displays_personalized_greeting_for_pavi(
    qtbot,
    migrated_repo: Repository,
) -> None:
    assert greeting_for_hour(8, "Pavi") == "Good morning, Pavi"
    assert greeting_for_hour(14, "Pavi") == "Good afternoon, Pavi"
    assert greeting_for_hour(19, "Pavi") == "Good evening, Pavi"

    paths = get_app_paths()
    window = DashboardWindow(icon=QIcon(), character_image=paths.character_image)
    qtbot.addWidget(window)

    settings = migrated_repo.get_settings()
    window.refresh(
        settings=settings,
        local_now=datetime(2026, 12, 30, 18, 30, tzinfo=IST),
        online=True,
        character_visible=True,
        last_reason="scheduled",
    )

    assert "Pavi" in window.greeting_label.text()
    assert "18:00" in window.schedule_value.text()
    assert "09:00" in window.schedule_value.text()
    assert "Asia/Kolkata" in window.timezone_label.text()
    assert window.connectivity_pill.text() == "Online"


def test_settings_dialog_saves_updated_schedule(
    qtbot,
    migrated_repo: Repository,
) -> None:
    settings = migrated_repo.get_settings()
    dialog = SettingsDialog(settings)
    qtbot.addWidget(dialog)

    dialog.weekday_time_edit.setTime(dialog.weekday_time_edit.time().fromString("19:15", "HH:mm"))
    dialog.weekend_time_edit.setTime(dialog.weekend_time_edit.time().fromString("10:00", "HH:mm"))
    dialog.offline_fallback_chk.setChecked(False)

    captured: list[dict[str, object]] = []
    dialog.settings_saved.connect(captured.append)
    dialog._on_save()

    assert len(captured) == 1
    assert captured[0]["weekday_activation_time"] == "19:15"
    assert captured[0]["weekend_activation_time"] == "10:00"
    assert captured[0]["offline_fallback_enabled"] is False
    assert dialog.offline_delay_spin.isEnabled() is False


def test_settings_dialog_rejects_invalid_timezone(
    qtbot,
    monkeypatch,
    migrated_repo: Repository,
) -> None:
    from PySide6.QtWidgets import QMessageBox

    warnings: list[str] = []
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        lambda _parent, title, text: warnings.append(f"{title}: {text}"),
    )

    dialog = SettingsDialog(migrated_repo.get_settings())
    qtbot.addWidget(dialog)
    dialog.timezone_combo.setCurrentText("Invalid/Zone")

    captured: list[dict[str, object]] = []
    dialog.settings_saved.connect(captured.append)
    dialog._on_save()

    assert captured == []
    assert len(warnings) == 1
    assert "Invalid Timezone" in warnings[0]
