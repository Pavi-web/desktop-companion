"""Tests for SQLite/SQLAlchemy schema, Alembic migrations, and persistence."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import inspect

from mayakannan.config import AppPaths
from mayakannan.db import Database, Repository, run_migrations

IST = ZoneInfo("Asia/Kolkata")


def test_alembic_creates_expected_tables_and_defaults(temp_paths: AppPaths) -> None:
    run_migrations(temp_paths.database_url, temp_paths.alembic_ini, temp_paths.alembic_dir)
    db = Database.from_path(temp_paths.db_path)
    try:
        tables = set(inspect(db.engine).get_table_names())
        assert {"app_settings", "activation_state", "activation_logs", "alembic_version"} <= tables

        repo = Repository(db)
        repo.ensure_initialized()
        settings = repo.get_settings()

        assert settings.user_full_name == "Pavithra"
        assert settings.user_display_name == "Pavi"
        assert settings.timezone == "Asia/Kolkata"
        assert settings.weekday_activation_time == "18:00"
        assert settings.weekend_activation_time == "09:00"
        assert settings.auto_startup_enabled is True
        assert settings.offline_fallback_enabled is True
    finally:
        db.dispose()


def test_settings_and_position_persist_across_reconnect(temp_paths: AppPaths) -> None:
    run_migrations(temp_paths.database_url, temp_paths.alembic_ini, temp_paths.alembic_dir)

    db1 = Database.from_path(temp_paths.db_path)
    repo1 = Repository(db1)
    repo1.ensure_initialized()
    repo1.update_settings(
        weekday_activation_time="19:30",
        weekend_activation_time="10:15",
        character_scale=1.2,
        character_always_on_top=False,
    )
    repo1.save_character_position(412, 238)
    db1.dispose()

    db2 = Database.from_path(temp_paths.db_path)
    repo2 = Repository(db2)
    reloaded = repo2.get_settings()
    db2.dispose()

    assert reloaded.weekday_activation_time == "19:30"
    assert reloaded.weekend_activation_time == "10:15"
    assert reloaded.character_scale == 1.2
    assert reloaded.character_always_on_top is False
    assert (reloaded.character_pos_x, reloaded.character_pos_y) == (412, 238)


def test_rejects_unknown_settings_field(migrated_repo: Repository) -> None:
    with pytest.raises(ValueError, match="Unsupported settings fields"):
        migrated_repo.update_settings(nonexistent_flag=True)


def test_validates_schedule_timezone_and_scale_bounds(migrated_repo: Repository) -> None:
    with pytest.raises(ValueError, match="HH:MM"):
        migrated_repo.update_settings(weekday_activation_time="invalid")
    with pytest.raises(ValueError, match="out of range"):
        migrated_repo.update_settings(weekday_activation_time="25:99")
    with pytest.raises(ValueError, match="Unknown IANA timezone"):
        migrated_repo.update_settings(timezone="Mars/Olympus_Mons")
    with pytest.raises(ValueError, match="character_scale"):
        migrated_repo.update_settings(character_scale=5.0)
    with pytest.raises(ValueError, match="offline_fallback_delay_seconds"):
        migrated_repo.update_settings(offline_fallback_delay_seconds=-5)


def test_migrations_are_idempotent(temp_paths: AppPaths) -> None:
    run_migrations(temp_paths.database_url, temp_paths.alembic_ini, temp_paths.alembic_dir)
    db = Database.from_path(temp_paths.db_path)
    repo = Repository(db)
    repo.update_settings(weekday_activation_time="19:45")
    db.dispose()

    # Re-running migrations at head preserves existing user settings.
    run_migrations(temp_paths.database_url, temp_paths.alembic_ini, temp_paths.alembic_dir)
    db2 = Database.from_path(temp_paths.db_path)
    repo2 = Repository(db2)
    assert repo2.get_settings().weekday_activation_time == "19:45"
    db2.dispose()


def test_activation_state_and_logs_persist(migrated_repo: Repository) -> None:
    now = datetime(2026, 12, 30, 18, 5, tzinfo=IST)
    state = migrated_repo.record_activation(
        occurred_at=now,
        local_date="2026-12-30",
        reason="scheduled",
        online=True,
        welcome_shown=True,
        notes="Evening check-in",
    )
    assert state.last_welcome_date == "2026-12-30"
    assert state.last_activation_reason == "scheduled"
    assert state.last_connectivity_state is True

    logs = migrated_repo.list_activation_logs()
    assert len(logs) == 1
    assert logs[0].reason == "scheduled"
    assert logs[0].welcome_shown is True
