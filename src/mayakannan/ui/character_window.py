"""Frameless, transparent, draggable, animated desktop character window."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Property, QPoint, QSize, Qt, Signal
from PySide6.QtGui import (
    QAction,
    QColor,
    QCursor,
    QMouseEvent,
    QMovie,
    QPainter,
    QPixmap,
)
from PySide6.QtWidgets import QMenu, QWidget

from mayakannan.config import BASE_CHARACTER_HEIGHT
from mayakannan.core.animation import StateAssetInfo
from mayakannan.core.dialogue import PERSONALITY_LABELS
from mayakannan.core.movement import clamp_to_available_screens, default_character_position
from .theme import PALETTE

logger = logging.getLogger(__name__)

# Small transparent padding around the sprite so tilt/bounce animations never clip.
_ANIM_PADDING = 18


class CharacterWindow(QWidget):
    """Transparent, frameless desktop companion sprite with drag, menu & motion support."""

    position_changed = Signal(int, int)
    open_dashboard_requested = Signal()
    open_settings_requested = Signal()
    hide_requested = Signal()
    talk_requested = Signal()
    motivate_requested = Signal()
    how_are_you_requested = Signal()
    quiet_requested = Signal(int)
    personality_change_requested = Signal(str)
    return_default_requested = Signal()
    preview_requested = Signal()
    dragging_changed = Signal(bool)
    moved = Signal()

    def __init__(
        self,
        image_path: Path,
        *,
        scale: float = 1.0,
        always_on_top: bool = True,
        saved_pos: tuple[int | None, int | None] = (None, None),
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.image_path = image_path
        self._scale = max(0.5, min(2.0, float(scale)))
        self._always_on_top = bool(always_on_top)
        self._dragging = False
        self._moved_during_drag = False
        self._drag_offset = QPoint()
        self._drag_start_pos = QPoint()
        self._current_personality = "best_friend"

        # Animation properties (fallback motion when dedicated sprite frames are absent)
        self._bob_offset = 0.0
        self._scale_factor = 1.0
        self._tilt_angle = 0.0
        self._blink_amount = 0.0

        self._base_pixmap = self._load_pixmap(image_path)
        self._source_pixmap = self._base_pixmap
        self._scaled_pixmap = QPixmap()
        self._movie: QMovie | None = None
        self._frame_pixmaps: list[QPixmap] = []

        self.setObjectName("MayaKannanCharacterWindow")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)
        self.setCursor(QCursor(Qt.CursorShape.OpenHandCursor))
        self.setToolTip("MayaKannan — Click to chat, drag to move, double-click for dashboard")

        self._apply_window_flags()
        self._rebuild_pixmap()

        x, y = saved_pos
        if x is not None and y is not None:
            self.move(clamp_to_available_screens(QPoint(int(x), int(y)), self.size()))
        else:
            self.move(default_character_position(self.size()))

    # --- Qt Properties for QPropertyAnimation ---
    def get_bob_offset(self) -> float:
        return self._bob_offset

    def set_bob_offset(self, value: float) -> None:
        self._bob_offset = float(value)
        self.update()

    bobOffset = Property(float, get_bob_offset, set_bob_offset)  # noqa: N815

    def get_scale_factor(self) -> float:
        return self._scale_factor

    def set_scale_factor(self, value: float) -> None:
        self._scale_factor = max(0.85, min(1.15, float(value)))
        self.update()

    scaleFactor = Property(float, get_scale_factor, set_scale_factor)  # noqa: N815

    def get_tilt_angle(self) -> float:
        return self._tilt_angle

    def set_tilt_angle(self, value: float) -> None:
        self._tilt_angle = max(-12.0, min(12.0, float(value)))
        self.update()

    tiltAngle = Property(float, get_tilt_angle, set_tilt_angle)  # noqa: N815

    def get_blink_amount(self) -> float:
        return self._blink_amount

    def set_blink_amount(self, value: float) -> None:
        self._blink_amount = max(0.0, min(0.8, float(value)))
        self.update()

    blinkAmount = Property(float, get_blink_amount, set_blink_amount)  # noqa: N815

    def is_dragging(self) -> bool:
        return self._dragging

    def set_personality_label(self, personality_mode: str) -> None:
        self._current_personality = personality_mode

    def set_state_asset(self, info: StateAssetInfo) -> None:
        """Swap in dedicated per-state artwork when present, else use base sprite."""
        if self._movie is not None:
            self._movie.stop()
            self._movie.deleteLater()
            self._movie = None
        self._frame_pixmaps.clear()

        if info.kind == "dedicated_asset" and info.paths:
            first = info.paths[0]
            if first.suffix.lower() in (".gif", ".webp"):
                movie = QMovie(str(first), parent=self)
                movie.frameChanged.connect(lambda _idx: self.update())
                movie.start()
                self._movie = movie
                return
            pix = QPixmap(str(first))
            if not pix.isNull():
                self._source_pixmap = pix
                self._rebuild_pixmap()
                return

        if self._source_pixmap is not self._base_pixmap:
            self._source_pixmap = self._base_pixmap
            self._rebuild_pixmap()

    def _apply_window_flags(self) -> None:
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if self._always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)

    def _load_pixmap(self, path: Path) -> QPixmap:
        pix = QPixmap(str(path))
        if pix.isNull():
            logger.warning("Character sprite missing at %s; using pastel fallback badge.", path)
            pix = QPixmap(160, 190)
            pix.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pix)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setBrush(QColor(PALETTE["lavender"]))
            painter.setPen(QColor(PALETTE["lavender_deep"]))
            painter.drawEllipse(12, 24, 136, 136)
            painter.setPen(QColor("#FFFFFF"))
            painter.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, "Maya\nKannan")
            painter.end()
        return pix

    def _rebuild_pixmap(self) -> None:
        dpr = max(1.0, float(self.devicePixelRatioF()))
        target_h = max(72, int(round(BASE_CHARACTER_HEIGHT * self._scale)))
        scaled = self._source_pixmap.scaledToHeight(
            int(round(target_h * dpr)),
            Qt.TransformationMode.SmoothTransformation,
        )
        scaled.setDevicePixelRatio(dpr)
        self._scaled_pixmap = scaled
        logical_w = max(1, int(round(scaled.width() / dpr))) + _ANIM_PADDING * 2
        logical_h = max(1, int(round(scaled.height() / dpr))) + _ANIM_PADDING * 2
        self.setFixedSize(QSize(logical_w, logical_h))
        self.update()

    def set_scale(self, scale: float) -> None:
        new_scale = max(0.5, min(2.0, float(scale)))
        if abs(new_scale - self._scale) < 0.01:
            return
        self._scale = new_scale
        self._rebuild_pixmap()
        self.move(clamp_to_available_screens(self.pos(), self.size()))

    def set_always_on_top(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if enabled == self._always_on_top:
            return
        was_visible = self.isVisible()
        current_pos = self.pos()
        self._always_on_top = enabled
        self._apply_window_flags()
        self.move(current_pos)
        if was_visible:
            self.show()

    def is_always_on_top(self) -> bool:
        return self._always_on_top

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt override
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        pix = self._movie.currentPixmap() if self._movie is not None else self._scaled_pixmap
        if pix.isNull():
            painter.end()
            return

        dpr = max(1.0, float(pix.devicePixelRatio()))
        draw_w = pix.width() / dpr
        draw_h = pix.height() / dpr

        # Anchor transform near bottom-center (feet) so hops/tilts look natural and grounded.
        cx = self.width() / 2.0
        anchor_y = self.height() - _ANIM_PADDING

        painter.translate(cx, anchor_y + self._bob_offset)
        if abs(self._tilt_angle) > 0.01:
            painter.rotate(self._tilt_angle)
        if abs(self._scale_factor - 1.0) > 0.001:
            painter.scale(self._scale_factor, self._scale_factor)

        if self._blink_amount > 0.01:
            painter.setOpacity(max(0.45, 1.0 - self._blink_amount * 0.45))

        painter.drawPixmap(int(-draw_w / 2.0), int(-draw_h), pix)
        painter.end()

    def moveEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().moveEvent(event)
        self.moved.emit()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt override
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._moved_during_drag = False
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._drag_start_pos = self.pos()
            self.setCursor(QCursor(Qt.CursorShape.ClosedHandCursor))
            self.dragging_changed.emit(True)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt override
        if self._dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            target = event.globalPosition().toPoint() - self._drag_offset
            if (target - self._drag_start_pos).manhattanLength() >= 6:
                self._moved_during_drag = True
            self.move(target)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt override
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            self.setCursor(QCursor(Qt.CursorShape.OpenHandCursor))
            self.dragging_changed.emit(False)
            clamped = clamp_to_available_screens(self.pos(), self.size())
            self.move(clamped)
            if self._moved_during_drag and clamped != self._drag_start_pos:
                self.position_changed.emit(clamped.x(), clamped.y())
            elif not self._moved_during_drag:
                # Plain left click opens Maya's compact interaction menu.
                self._show_interaction_menu(event.globalPosition().toPoint())
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt override
        if event.button() == Qt.MouseButton.LeftButton:
            self.open_dashboard_requested.emit()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def contextMenuEvent(self, event) -> None:  # noqa: N802 - Qt override
        self._show_interaction_menu(event.globalPos())

    def build_interaction_menu(self) -> QMenu:
        """Build MayaKannan's compact interaction menu."""
        menu = QMenu(self)

        talk_act = QAction("Talk to Maya", menu)
        talk_act.triggered.connect(self.talk_requested.emit)
        motivate_act = QAction("Motivate me", menu)
        motivate_act.triggered.connect(self.motivate_requested.emit)
        how_act = QAction("How are you?", menu)
        how_act.triggered.connect(self.how_are_you_requested.emit)
        quiet_act = QAction("Be quiet for a while (30 min)", menu)
        quiet_act.triggered.connect(lambda: self.quiet_requested.emit(30 * 60))

        personality_menu = menu.addMenu("Change personality")
        for key, label in PERSONALITY_LABELS.items():
            act = QAction(label, personality_menu)
            act.setCheckable(True)
            act.setChecked(key == self._current_personality)
            act.triggered.connect(lambda _checked=False, k=key: self.personality_change_requested.emit(k))
            personality_menu.addAction(act)

        reset_pos_act = QAction("Return to default position", menu)
        reset_pos_act.triggered.connect(self.return_default_requested.emit)
        dashboard_act = QAction("Open Dashboard", menu)
        dashboard_act.triggered.connect(self.open_dashboard_requested.emit)
        hide_act = QAction("Hide character", menu)
        hide_act.triggered.connect(self.hide_requested.emit)
        settings_act = QAction("Settings", menu)
        settings_act.triggered.connect(self.open_settings_requested.emit)
        preview_act = QAction("Developer Preview...", menu)
        preview_act.triggered.connect(self.preview_requested.emit)

        menu.insertAction(personality_menu.menuAction(), talk_act)
        menu.insertAction(personality_menu.menuAction(), motivate_act)
        menu.insertAction(personality_menu.menuAction(), how_act)
        menu.insertAction(personality_menu.menuAction(), quiet_act)
        menu.insertSeparator(personality_menu.menuAction())
        menu.addAction(reset_pos_act)
        menu.addAction(dashboard_act)
        menu.addSeparator()
        menu.addAction(hide_act)
        menu.addAction(settings_act)
        menu.addAction(preview_act)
        return menu

    def _show_interaction_menu(self, global_pos: QPoint) -> None:
        menu = self.build_interaction_menu()
        menu.exec(global_pos)
