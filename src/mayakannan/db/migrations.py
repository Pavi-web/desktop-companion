"""Programmatic Alembic migration runner."""

from __future__ import annotations

import logging
from pathlib import Path

from alembic import command
from alembic.config import Config

logger = logging.getLogger(__name__)


def run_migrations(
    database_url: str,
    alembic_ini: Path,
    alembic_dir: Path,
) -> None:
    """Upgrade the target database to the latest Alembic head revision."""
    cfg = Config(str(alembic_ini))
    cfg.set_main_option("script_location", str(alembic_dir))
    cfg.set_main_option("sqlalchemy.url", database_url)
    logger.info("Running Alembic migrations on %s", database_url)
    command.upgrade(cfg, "head")
