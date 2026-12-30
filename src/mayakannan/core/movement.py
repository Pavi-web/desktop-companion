"""Smooth desktop movement controller with screen bounds & multi-monitor safety."""

from __future__ import annotations

import random
from typing import Callable

from PySide6.QtCore import QEasingCurve, QObject, QPoint, QPropertyAnimation, QSize, QTimer, Signal
from PySide6.QtGui import QGuiApplication

from .animation import AnimationController, CharacterState


def clamp_to_available_screens(pos: QPoint, size: QSize) -> QPoint:
    """Keep the character window completely inside available desktop bounds."""
    screens = QGuiApplication.screens()
    if not screens:
        return pos

    # Pick the screen containing the center (or closest intersecting screen).
    center = QPoint(pos.x() + size.width() // 2, pos.y() + size.height() // 2)
    target_screen = None
    for screen in screens:
        if screen.availableGeometry().contains(center):
            target_screen = screen
            break

    if target_screen is None:
        window_center = center
        target_screen = min(
            screens,
            key=lambda s: (
                (s.availableGeometry().center().x() - window_center.x()) ** 2
                + (s.availableGeometry().center().y() - window_center.y()) ** 2
            ),
        )

    avail = target_screen.availableGeometry()
    max_x = max(avail.left(), avail.right() - size.width() + 1)
    max_y = max(avail.top(), avail.bottom() - size.height() + 1)
    return QPoint(
        max(avail.left(), min(pos.x(), max_x)),
        max(avail.top(), min(pos.y(), max_y)),
    )


def default_character_position(size: QSize, margin_right: int = 24, margin_bottom: int = 16) -> QPoint:
    """Return bottom-right corner above the taskbar on the primary screen."""
    primary = QGuiApplication.primaryScreen()
    if primary is None:
        return QPoint(100, 100)
    avail = primary.availableGeometry()
    return clamp_to_available_screens(
        QPoint(
            avail.right() - size.width() - margin_right + 1,
            avail.bottom() - size.height() - margin_bottom + 1,
        ),
        size,
    )


class DesktopMovementController(QObject):
    """Handles smooth sliding moves, optional idle wandering, and return-to-default."""

    position_committed = Signal(int, int)

    def __init__(
        self,
        window,
        animation_controller: AnimationController | None = None,
        *,
        can_auto_move: Callable[[], bool] | None = None,
        movement_enabled: bool = False,
        wander_interval_ms: int = 120_000,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._window = window
        self._anim = animation_controller
        self._can_auto_move = can_auto_move or (lambda: False)
        self._movement_enabled = bool(movement_enabled)
        self._move_anim: QPropertyAnimation | None = None
        self._wander_timer = QTimer(self)
        self._wander_timer.setInterval(wander_interval_ms)
        self._wander_timer.timeout.connect(self._maybe_wander)
        self._update_timer_state()

    @property
    def movement_enabled(self) -> bool:
        return self._movement_enabled

    def set_enabled(self, enabled: bool) -> None:
        self._movement_enabled = bool(enabled)
        if not self._movement_enabled:
            self.stop_motion()
        self._update_timer_state()

    def pause(self) -> None:
        self._wander_timer.stop()
        self.stop_motion()

    def resume(self) -> None:
        self._update_timer_state()

    def stop_motion(self) -> None:
        if self._move_anim is not None:
            self._move_anim.stop()
            self._move_anim.deleteLater()
            self._move_anim = None
            if self._anim is not None and self._anim.current_state == CharacterState.WALKING:
                self._anim.set_state(CharacterState.IDLE)

    def move_to(
        self,
        target: QPoint,
        *,
        duration_ms: int = 900,
        persist: bool = True,
        animate: bool = True,
    ) -> QPoint:
        """Smoothly slide MayaKannan to a boundary-clamped position."""
        self.stop_motion()
        clamped = clamp_to_available_screens(target, self._window.size())
        if not animate or (self._anim is not None and self._anim.reduced_motion):
            self._window.move(clamped)
            if persist:
                self.position_committed.emit(clamped.x(), clamped.y())
            return clamped

        if self._anim is not None:
            self._anim.set_state(CharacterState.WALKING)

        anim = QPropertyAnimation(self._window, b"pos", self)
        anim.setStartValue(self._window.pos())
        anim.setEndValue(clamped)
        anim.setDuration(max(200, duration_ms))
        anim.setEasingCurve(QEasingCurve.Type.InOutCubic)

        def _finish() -> None:
            if self._move_anim is anim:
                self._move_anim = None
            if self._anim is not None and self._anim.current_state == CharacterState.WALKING:
                self._anim.set_state(CharacterState.IDLE)
            if persist:
                self.position_committed.emit(clamped.x(), clamped.y())

        anim.finished.connect(_finish)
        self._move_anim = anim
        anim.start()
        return clamped

    def return_to_default(self, *, animate: bool = True) -> QPoint:
        target = default_character_position(self._window.size())
        return self.move_to(target, duration_ms=700, persist=True, animate=animate)

    def preview_hop_walk(self) -> QPoint:
        """Short safe step inside the same monitor for Developer Preview."""
        size = self._window.size()
        current = self._window.pos()
        delta_x = -120 if current.x() > 260 else 120
        target = clamp_to_available_screens(QPoint(current.x() + delta_x, current.y()), size)
        return self.move_to(target, duration_ms=850, persist=False, animate=True)

    def _update_timer_state(self) -> None:
        if self._movement_enabled:
            if not self._wander_timer.isActive():
                self._wander_timer.start()
        else:
            self._wander_timer.stop()

    def _maybe_wander(self) -> None:
        if not self._movement_enabled or not self._can_auto_move():
            return
        screen = self._window.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        size = self._window.size()
        # Gently stroll near the lower edge so Maya never floats over center workspace controls.
        y_floor = max(avail.top(), avail.bottom() - size.height() - 16)
        x_min = avail.left() + 32
        x_max = max(x_min, avail.right() - size.width() - 24)
        # Keep short hops so motion feels calm, not erratic.
        step = random.choice([-140, -90, 90, 140])
        target_x = max(x_min, min(x_max, self._window.x() + step))
        self.move_to(QPoint(target_x, y_floor), duration_ms=1400, persist=False, animate=True)
