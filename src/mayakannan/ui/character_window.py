"""Frameless, transparent, draggable desktop character window for MayaKannan."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import (
    QAction,
    QColor,
    QCursor,
    QGuiApplication,
    QMouseEvent,
    QPainter,
    QPixmap,
)
from PySide6.QtWidgets import QMenu, QWidget

from .theme import PALETTE

logger = logging.getLogger(__name__)

BASE_CHARACTER_HEIGHT = 240


def clamp_to_available_screens(pos: QPoint, size: QSize) -> QPoint:
    """Keep the character window visible within the available desktop geometry."""
    screens = QGuiApplication.screens()
    if not screens:
        return pos

    window_rect = QRect(pos, size)
    for screen in screens:
        if screen.availableGeometry().intersects(window_rect):
            avail = screen.availableGeometry()
            x = max(avail.left(), min(pos.x(), avail.right() - size.width() + 1))
            y = max(avail.top(), min(pos.y(), avail.bottom() - size.height() + 1))
            return QPoint(x, y)

    primary = QGuiApplication.primaryScreen()
    if primary is None:
        return pos
    avail = primary.availableGeometry()
    return QPoint(
        max(avail.left(), avail.right() - size.width() - 28),
        max(avail.top(), avail.bottom() - size.height() - 28),
    )


def default_character_position(size: QSize) -> QPoint:
    """Place MayaKannan cleanly near the bottom-right corner of the primary screen."""
    primary = QGuiApplication.primaryScreen()
    if primary is None:
        return QPoint(100, 100)
    avail = primary.availableGeometry()
    return QPoint(avail.right() - size.width() - 32, avail.bottom() - size.height() - 20)


class CharacterWindow(QWidget):
    """Transparent, frameless desktop companion sprite with drag-to-reposition."""

    position_changed = Signal(int, int)
    open_dashboard_requested = Signal()
    open_settings_requested = Signal()
    hide_requested = Signal()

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
        self._drag_offset = QPoint()
        self._drag_start_pos = QPoint()
        self._source_pixmap = self._load_pixmap(image_path)
        self._scaled_pixmap = QPixmap()

        self.setObjectName("MayaKannanCharacterWindow")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)
        self.setCursor(QCursor(Qt.CursorShape.OpenHandCursor))
        self.setToolTip("MayaKannan — Drag to move, double-click to open")

        self._apply_window_flags()
        self._rebuild_pixmap()

        x, y = saved_pos
        if x is not None and y is not None:
            self.move(clamp_to_available_screens(QPoint(int(x), int(y)), self.size()))
        else:
            self.move(default_character_position(self.size()))

    def _apply_window_flags(self) -> None:
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if self._always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)

    def _load_pixmap(self, path: Path) -> QPixmap:
        pix = QPixmap(str(path))
        if pix.isNull():
            logger.warning("Character sprite missing at %s; using pastel fallback badge.", path)
            pix = QPixmap(200, 240)
            pix.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pix)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setBrush(QColor(PALETTE["lavender"]))
            painter.setPen(QColor(PALETTE["lavender_deep"]))
            painter.drawEllipse(20, 40, 160, 160)
            painter.setPen(QColor("#FFFFFF"))
            painter.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, "Maya\nKannan")
            painter.end()
        return pix

    def _rebuild_pixmap(self) -> None:
        dpr = max(1.0, float(self.devicePixelRatioF()))
        target_h = max(80, int(round(BASE_CHARACTER_HEIGHT * self._scale)))
        scaled = self._source_pixmap.scaledToHeight(
            int(round(target_h * dpr)),
            Qt.TransformationMode.SmoothTransformation,
        )
        scaled.setDevicePixelRatio(dpr)
        self._scaled_pixmap = scaled
        logical_w = max(1, int(round(scaled.width() / dpr)))
        logical_h = max(1, int(round(scaled.height() / dpr)))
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
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.drawPixmap(0, 0, self._scaled_pixmap)
        painter.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt override
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._drag_start_pos = self.pos()
            self.setCursor(QCursor(Qt.CursorShape.ClosedHandCursor))
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt override
        if self._dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            target = event.globalPosition().toPoint() - self._drag_offset
            self.move(target)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt override
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            self.setCursor(QCursor(Qt.CursorShape.OpenHandCursor))
            clamped = clamp_to_available_screens(self.pos(), self.size())
            self.move(clamped)
            if clamped != self._drag_start_pos:
                self.position_changed.emit(clamped.x(), clamped.y())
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
        menu = QMenu(self)
        open_action = QAction("Open Dashboard", menu)
        open_action.triggered.connect(self.open_dashboard_requested.emit)
        settings_action = QAction("Settings", menu)
        settings_action.triggered.connect(self.open_settings_requested.emit)
        hide_action = QAction("Hide MayaKannan", menu)
        hide_action.triggered.connect(self.hide_requested.emit)
        menu.addAction(open_action)
        menu.addAction(settings_action)
        menu.addSeparator()
        menu.addAction(hide_action)
        menu.exec(event.globalPos())
