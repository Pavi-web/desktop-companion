"""Shared pytest and pytest-qt fixtures for MayaKannan."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from mayakannan.config import AppPaths, get_app_paths
from mayakannan.core.clock import FakeClock
from mayakannan.db import Database, Repository, run_migrations

IST = ZoneInfo("Asia/Kolkata")


@pytest.fixture()
def temp_paths(tmp_path: Path) -> AppPaths:
    paths = get_app_paths(data_dir_override=tmp_path / "data")
    paths.ensure_dirs()
    return paths


@pytest.fixture()
def migrated_repo(temp_paths: AppPaths) -> Repository:
    run_migrations(temp_paths.database_url, temp_paths.alembic_ini, temp_paths.alembic_dir)
    db = Database.from_path(temp_paths.db_path)
    repo = Repository(db)
    repo.ensure_initialized()
    yield repo
    db.dispose()


@pytest.fixture()
def fake_clock() -> FakeClock:
    # Wednesday 2026-12-30 15:00 IST (before weekday 18:00 activation)
    return FakeClock(datetime(2026, 12, 30, 15, 0, 0, tzinfo=IST))
