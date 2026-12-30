"""pytest-qt tests for the transparent, frameless, draggable desktop character."""

from __future__ import annotations

from pathlib import Path

from PIL import Image
from PySide6.QtCore import QPoint, Qt

from mayakannan.config import get_app_paths
from mayakannan.ui.character_window import CharacterWindow


def test_character_sprite_has_transparent_background() -> None:
    sprite = get_app_paths().character_image
    assert sprite.exists(), f"Expected background-removed sprite at {sprite}"
    img = Image.open(sprite)
    assert img.mode == "RGBA"
    alpha = img.getchannel("A")
    # Corners must be transparent and interior must contain opaque pixels.
    assert alpha.getpixel((0, 0)) == 0
    assert alpha.getextrema()[1] == 255


def test_character_window_flags_and_drag_persistence(qtbot) -> None:
    sprite = get_app_paths().character_image
    win = CharacterWindow(sprite, scale=1.0, always_on_top=True, saved_pos=(120, 140))
    qtbot.addWidget(win)
    win.show()

    flags = win.windowFlags()
    assert bool(flags & Qt.WindowType.FramelessWindowHint)
    assert bool(flags & Qt.WindowType.WindowStaysOnTopHint)
    assert win.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    moved: list[tuple[int, int]] = []
    win.position_changed.connect(lambda x, y: moved.append((x, y)))

    start_pos = win.pos()
    center = QPoint(win.width() // 2, win.height() // 2)
    qtbot.mousePress(win, Qt.MouseButton.LeftButton, pos=center)
    qtbot.mouseMove(win, pos=center + QPoint(45, 30))
    qtbot.mouseRelease(win, Qt.MouseButton.LeftButton, pos=center + QPoint(45, 30))

    assert win.pos() != start_pos
    assert len(moved) == 1
    assert moved[0] == (win.x(), win.y())


def test_character_window_fallback_when_sprite_missing(qtbot, tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.png"
    win = CharacterWindow(missing)
    qtbot.addWidget(win)
    assert win.width() > 0
    assert win.height() > 0
