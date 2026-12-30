"""Phase 2 tests for character assets, animations, movement, and Phase 1->2 migration."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from alembic import command
from alembic.config import Config
from PIL import Image
from PySide6.QtCore import QPoint
from sqlalchemy import text

from mayakannan.config import AppPaths
from mayakannan.core.animation import (
    AnimationController,
    CharacterAssetRegistry,
    CharacterState,
)
from mayakannan.core.movement import DesktopMovementController, clamp_to_available_screens
from mayakannan.db import Database, Repository
from mayakannan.ui.character_window import CharacterWindow
from mayakannan.ui.preview_dialog import DeveloperPreviewDialog


def test_migration_0001_to_0002_preserves_existing_phase1_data(temp_paths: AppPaths) -> None:
    cfg = Config(str(temp_paths.alembic_ini))
    cfg.set_main_option("script_location", str(temp_paths.alembic_dir))
    cfg.set_main_option("sqlalchemy.url", temp_paths.database_url)

    # Upgrade only to Phase 1 revision 0001 and insert Pavi's existing data.
    command.upgrade(cfg, "0001_initial_schema")
    db = Database.from_path(temp_paths.db_path)
    with db.engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app_settings "
                "(id, user_display_name, user_full_name, timezone, weekday_activation_time, "
                "weekend_activation_time, auto_startup_enabled, offline_fallback_enabled, "
                "offline_fallback_delay_seconds, character_visible, character_always_on_top, "
                "character_scale, character_pos_x, character_pos_y, updated_at) "
                "VALUES (1, 'Pavi', 'Pavithra', 'Asia/Kolkata', '18:30', '09:30', 1, 1, 20, 1, 1, 1.2, 420, 310, :ts)"
            ),
            {"ts": datetime.now(timezone.utc)},
        )
    db.dispose()

    # Now upgrade to head (0002) and verify all Phase 1 fields survived intact.
    command.upgrade(cfg, "head")
    db2 = Database.from_path(temp_paths.db_path)
    repo = Repository(db2)
    s = repo.get_settings()
    db2.dispose()

    assert s.user_display_name == "Pavi"
    assert s.weekday_activation_time == "18:30"
    assert s.weekend_activation_time == "09:30"
    assert (s.character_pos_x, s.character_pos_y) == (420, 310)
    assert s.character_scale == 1.2
    # New Phase 2 defaults
    assert s.movement_enabled is False
    assert s.animation_enabled is True
    assert s.reduced_motion is False
    assert s.personality_mode == "best_friend"
    assert s.preferred_language == "mixed"
    assert s.voice_enabled is False


def test_asset_registry_reports_fallback_and_detects_dedicated_asset(tmp_path: Path) -> None:
    base = tmp_path / "mayakannan.png"
    states_dir = tmp_path / "states"
    states_dir.mkdir()
    Image.new("RGBA", (64, 64), (200, 100, 200, 255)).save(base)

    registry = CharacterAssetRegistry(base, states_dir)
    # Without per-state art, all 14 states honestly report fallback_motion.
    inventory = registry.inventory()
    assert len(inventory) == 14
    assert all(info.kind == "fallback_motion" for info in inventory)

    # Dropping a dedicated PNG upgrades that single state automatically.
    Image.new("RGBA", (64, 64), (100, 200, 255, 255)).save(states_dir / "happy.png")
    assert registry.resolve(CharacterState.HAPPY).kind == "dedicated_asset"
    assert registry.resolve(CharacterState.WAVING).kind == "fallback_motion"


def test_animation_controller_transitions_pause_and_reduced_motion(qtbot, tmp_path: Path) -> None:
    base = tmp_path / "mayakannan.png"
    Image.new("RGBA", (80, 100), (200, 150, 220, 255)).save(base)
    win = CharacterWindow(base, scale=1.0)
    qtbot.addWidget(win)
    registry = CharacterAssetRegistry(base, tmp_path / "states")
    anim = AnimationController(win, registry, animation_enabled=True, reduced_motion=False)

    # Every state must execute cleanly without errors.
    for st in CharacterState:
        info = anim.set_state(st, duration_ms=500)
        assert info.state == st
        assert anim.current_state == st

    # Temporary state returns automatically to IDLE.
    anim.set_state(CharacterState.HAPPY, duration_ms=420)
    qtbot.waitUntil(lambda: anim.current_state == CharacterState.IDLE, timeout=1500)

    # Pause stops motion and resets transforms.
    anim.pause()
    assert anim.is_paused is True
    assert win.get_bob_offset() == 0.0
    assert win.get_tilt_angle() == 0.0

    # Reduced motion and disabled mode both work safely.
    anim.resume()
    anim.configure(animation_enabled=True, reduced_motion=True)
    anim.set_state(CharacterState.EXCITED)
    assert anim.reduced_motion is True
    anim.configure(animation_enabled=False, reduced_motion=False)
    assert anim.animation_enabled is False
    anim.stop()


def test_movement_clamps_bounds_and_returns_default(qtbot, tmp_path: Path) -> None:
    base = tmp_path / "mayakannan.png"
    Image.new("RGBA", (80, 100), (200, 150, 220, 255)).save(base)
    win = CharacterWindow(base, scale=1.0)
    qtbot.addWidget(win)
    mover = DesktopMovementController(win, movement_enabled=False)

    # Far off-screen coordinates must clamp inside desktop bounds.
    clamped = clamp_to_available_screens(QPoint(-9999, 99999), win.size())
    assert clamped.x() >= -1000
    assert clamped.y() >= -1000

    committed: list[tuple[int, int]] = []
    mover.position_committed.connect(lambda x, y: committed.append((x, y)))
    target = mover.move_to(QPoint(-5000, -5000), animate=False, persist=True)
    assert win.pos() == target
    assert committed[-1] == (target.x(), target.y())

    # Default size is compact (smaller than Phase 1's 240px height).
    assert win.height() < 240
    default_pos = mover.return_to_default(animate=False)
    assert win.pos() == default_pos


def test_preview_dialog_labels_fallback_honestly(qtbot, tmp_path: Path) -> None:
    base = tmp_path / "mayakannan.png"
    Image.new("RGBA", (64, 64), (200, 150, 220, 255)).save(base)
    registry = CharacterAssetRegistry(base, tmp_path / "states")
    dialog = DeveloperPreviewDialog(registry, malayalam_voice_available=False)
    qtbot.addWidget(dialog)

    assert dialog.state_combo.count() == len(CharacterState)
    assert "Fallback" in dialog.state_combo.itemText(0)
    assert "Fallback motion" in dialog.asset_status_label.text()
