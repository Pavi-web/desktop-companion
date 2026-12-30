"""Application paths, defaults, and constants for MayaKannan."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

APP_NAME = "MayaKannan"
TASK_SCHEDULER_NAME = "MayaKannanCompanion"
DEFAULT_USER_FULL_NAME = "Pavithra"
DEFAULT_USER_DISPLAY_NAME = "Pavi"
DEFAULT_TIMEZONE = "Asia/Kolkata"
DEFAULT_WEEKDAY_ACTIVATION = "18:00"
DEFAULT_WEEKEND_ACTIVATION = "09:00"
DEFAULT_OFFLINE_FALLBACK_DELAY_SECONDS = 20
DEFAULT_HEARTBEAT_INTERVAL_MS = 30_000
DEFAULT_CONNECTIVITY_CHECK_INTERVAL_MS = 30_000
DEFAULT_PERSONALITY_MODE = "best_friend"
DEFAULT_PREFERRED_LANGUAGE = "mixed"
DEFAULT_BUBBLE_DURATION_SECONDS = 10
DEFAULT_VOICE_VOLUME = 0.7
DEFAULT_VOICE_RATE = 0.0
DEFAULT_CONVERSATION_COOLDOWN_SECONDS = 90
BASE_CHARACTER_HEIGHT = 176


def _resolve_repo_root() -> Path:
    """Return project root when running from source checkout."""
    return Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class AppPaths:
    """Resolved filesystem paths used by the application."""

    root_dir: Path
    data_dir: Path
    db_path: Path
    logs_dir: Path
    assets_dir: Path
    character_image: Path
    character_states_dir: Path
    tray_icon: Path
    app_ico: Path
    alembic_ini: Path
    alembic_dir: Path

    @property
    def database_url(self) -> str:
        """SQLAlchemy SQLite URL with forward slashes for Windows safety."""
        return f"sqlite:///{self.db_path.resolve().as_posix()}"

    def ensure_dirs(self) -> None:
        """Create required writable directories if they do not exist."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)


def get_app_paths(data_dir_override: Path | str | None = None) -> AppPaths:
    """Resolve application paths honoring MAYAKANNAN_DATA_DIR override."""
    root_dir = _resolve_repo_root()
    if data_dir_override is not None:
        data_dir = Path(data_dir_override)
    elif env_dir := os.environ.get("MAYAKANNAN_DATA_DIR"):
        data_dir = Path(env_dir)
    elif local_app_data := os.environ.get("LOCALAPPDATA"):
        data_dir = Path(local_app_data) / APP_NAME
    else:
        data_dir = Path.home() / f".{APP_NAME.lower()}"

    assets_dir = root_dir / "assets"
    return AppPaths(
        root_dir=root_dir,
        data_dir=data_dir,
        db_path=data_dir / "mayakannan.db",
        logs_dir=data_dir / "logs",
        assets_dir=assets_dir,
        character_image=assets_dir / "character" / "mayakannan.png",
        character_states_dir=assets_dir / "character" / "states",
        tray_icon=assets_dir / "icons" / "mayakannan_tray.png",
        app_ico=assets_dir / "icons" / "mayakannan.ico",
        alembic_ini=root_dir / "alembic.ini",
        alembic_dir=root_dir / "alembic",
    )
