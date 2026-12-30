"""Character state machine, replaceable asset registry, and Qt animation controller."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Literal, Protocol

from PySide6.QtCore import (
    QEasingCurve,
    QObject,
    QParallelAnimationGroup,
    QPropertyAnimation,
    QSequentialAnimationGroup,
    QTimer,
    Signal,
)

logger = logging.getLogger(__name__)

AssetKind = Literal["dedicated_asset", "fallback_motion"]


class CharacterState(str, Enum):
    """Supported MayaKannan character expression and activity states."""

    IDLE = "idle"
    BLINKING = "blinking"
    WAVING = "waving"
    TALKING = "talking"
    WALKING = "walking"
    THINKING = "thinking"
    HAPPY = "happy"
    EXCITED = "excited"
    PLAYFULLY_ANGRY = "playfully_angry"
    CONCERNED = "concerned"
    DISAPPOINTED = "disappointed"
    CELEBRATING = "celebrating"
    WAITING = "waiting"
    SLEEPING = "sleeping"


TEMPORARY_STATES: frozenset[CharacterState] = frozenset(
    {
        CharacterState.BLINKING,
        CharacterState.WAVING,
        CharacterState.TALKING,
        CharacterState.HAPPY,
        CharacterState.EXCITED,
        CharacterState.PLAYFULLY_ANGRY,
        CharacterState.CONCERNED,
        CharacterState.DISAPPOINTED,
        CharacterState.CELEBRATING,
    }
)


@dataclass(frozen=True)
class StateAssetInfo:
    """Metadata describing how a state is visually rendered."""

    state: CharacterState
    kind: AssetKind
    paths: tuple[Path, ...]
    description: str


class CharacterAssetRegistry:
    """Resolves dedicated per-state artwork or reports honest fallback usage."""

    def __init__(self, base_sprite: Path, states_dir: Path | None = None) -> None:
        self.base_sprite = base_sprite
        self.states_dir = states_dir or (base_sprite.parent / "states")

    def resolve(self, state: CharacterState) -> StateAssetInfo:
        name = state.value
        if self.states_dir.exists():
            # Frame sequence folder: states/<state>/frame_*.png
            seq_dir = self.states_dir / name
            if seq_dir.is_dir():
                frames = tuple(sorted(seq_dir.glob("*.png")))
                if frames:
                    return StateAssetInfo(
                        state=state,
                        kind="dedicated_asset",
                        paths=frames,
                        description=f"Dedicated frame sequence ({len(frames)} frames)",
                    )

            # Single image or animated GIF/WebP: states/<state>.{png,gif,webp}
            for ext in (".gif", ".webp", ".png"):
                candidate = self.states_dir / f"{name}{ext}"
                if candidate.exists():
                    return StateAssetInfo(
                        state=state,
                        kind="dedicated_asset",
                        paths=(candidate,),
                        description=f"Dedicated {ext.upper().lstrip('.')} artwork",
                    )

        return StateAssetInfo(
            state=state,
            kind="fallback_motion",
            paths=(self.base_sprite,) if self.base_sprite.exists() else (),
            description=f"Fallback motion on base sprite ({_fallback_description(state)})",
        )

    def inventory(self) -> list[StateAssetInfo]:
        return [self.resolve(state) for state in CharacterState]


def _fallback_description(state: CharacterState) -> str:
    descriptions = {
        CharacterState.IDLE: "gentle breathing & micro-bob",
        CharacterState.BLINKING: "subtle eyelid-dim pulse",
        CharacterState.WAVING: "friendly side-to-side tilt",
        CharacterState.TALKING: "soft speaking hop",
        CharacterState.WALKING: "rhythmic stepping tilt & bob",
        CharacterState.THINKING: "slow contemplative tilt",
        CharacterState.HAPPY: "warm cheerful bounce",
        CharacterState.EXCITED: "energetic double hop",
        CharacterState.PLAYFULLY_ANGRY: "quick playful shake",
        CharacterState.CONCERNED: "gentle lean forward",
        CharacterState.DISAPPOINTED: "slow soft dip",
        CharacterState.CELEBRATING: "joyful triple bounce & tilt",
        CharacterState.WAITING: "patient slow breathing",
        CharacterState.SLEEPING: "calm drowsy sway & dim",
    }
    return descriptions.get(state, "gentle breathing")


class AnimatableTarget(Protocol):
    """Qt properties expected on the animated character widget."""

    def get_bob_offset(self) -> float: ...
    def set_bob_offset(self, value: float) -> None: ...
    def get_scale_factor(self) -> float: ...
    def set_scale_factor(self, value: float) -> None: ...
    def get_tilt_angle(self) -> float: ...
    def set_tilt_angle(self, value: float) -> None: ...
    def get_blink_amount(self) -> float: ...
    def set_blink_amount(self, value: float) -> None: ...
    def set_state_asset(self, info: StateAssetInfo) -> None: ...


class AnimationController(QObject):
    """Manages smooth, non-conflicting PySide6 animations for MayaKannan."""

    state_changed = Signal(str, str)  # state_value, asset_kind

    def __init__(
        self,
        target: QObject,
        asset_registry: CharacterAssetRegistry,
        *,
        animation_enabled: bool = True,
        reduced_motion: bool = False,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._target = target
        self.asset_registry = asset_registry
        self._animation_enabled = bool(animation_enabled)
        self._reduced_motion = bool(reduced_motion)
        self._paused = False
        self._current_state = CharacterState.IDLE
        self._active_group: QParallelAnimationGroup | QSequentialAnimationGroup | None = None
        self._return_timer = QTimer(self)
        self._return_timer.setSingleShot(True)
        self._return_timer.timeout.connect(self._return_to_idle)

        # Occasional subtle blink timer while idle.
        self._blink_timer = QTimer(self)
        self._blink_timer.setInterval(7_500)
        self._blink_timer.timeout.connect(self._maybe_blink)

    @property
    def current_state(self) -> CharacterState:
        return self._current_state

    @property
    def is_paused(self) -> bool:
        return self._paused

    @property
    def animation_enabled(self) -> bool:
        return self._animation_enabled

    @property
    def reduced_motion(self) -> bool:
        return self._reduced_motion

    def configure(self, *, animation_enabled: bool, reduced_motion: bool) -> None:
        self._animation_enabled = bool(animation_enabled)
        self._reduced_motion = bool(reduced_motion)
        if not self._animation_enabled or self._paused:
            self._stop_active()
            self._blink_timer.stop()
            self._reset_transforms()
        else:
            self.set_state(self._current_state)

    def pause(self) -> None:
        """Pause all animations and idle timers (e.g. when hidden)."""
        self._paused = True
        self._blink_timer.stop()
        self._return_timer.stop()
        self._stop_active()
        self._reset_transforms()

    def resume(self) -> None:
        """Resume animations if enabled."""
        if not self._paused:
            return
        self._paused = False
        if self._animation_enabled:
            self.set_state(self._current_state)

    def set_state(
        self,
        state: CharacterState | str,
        *,
        duration_ms: int | None = None,
    ) -> StateAssetInfo:
        """Transition cleanly to a character state without overlapping animations."""
        resolved_state = state if isinstance(state, CharacterState) else CharacterState(state)
        self._current_state = resolved_state
        asset_info = self.asset_registry.resolve(resolved_state)

        if hasattr(self._target, "set_state_asset"):
            self._target.set_state_asset(asset_info)

        self._stop_active()
        self._return_timer.stop()

        if resolved_state == CharacterState.IDLE and not self._paused and self._animation_enabled:
            self._blink_timer.start()
        else:
            self._blink_timer.stop()

        if self._paused or not self._animation_enabled:
            self._reset_transforms()
            self.state_changed.emit(resolved_state.value, asset_info.kind)
            return asset_info

        group = self._build_animation_for(resolved_state)
        if group is not None:
            self._active_group = group
            group.start()

        if resolved_state in TEMPORARY_STATES:
            auto_ms = duration_ms if duration_ms is not None else _default_return_ms(resolved_state)
            self._return_timer.start(max(400, auto_ms))

        self.state_changed.emit(resolved_state.value, asset_info.kind)
        return asset_info

    def stop(self) -> None:
        self._blink_timer.stop()
        self._return_timer.stop()
        self._stop_active()
        self._reset_transforms()

    def _return_to_idle(self) -> None:
        if self._current_state != CharacterState.IDLE and not self._paused:
            self.set_state(CharacterState.IDLE)

    def _maybe_blink(self) -> None:
        if (
            self._current_state == CharacterState.IDLE
            and not self._paused
            and self._animation_enabled
            and not self._reduced_motion
        ):
            self.set_state(CharacterState.BLINKING, duration_ms=520)

    def _stop_active(self) -> None:
        if self._active_group is not None:
            self._active_group.stop()
            self._active_group.deleteLater()
            self._active_group = None

    def _reset_transforms(self) -> None:
        for prop, val in (
            ("bobOffset", 0.0),
            ("scaleFactor", 1.0),
            ("tiltAngle", 0.0),
            ("blinkAmount", 0.0),
        ):
            self._target.setProperty(prop, val)

    def _prop_seq(
        self,
        prop_name: bytes,
        keyframes: list[tuple[float, float, int]],
        *,
        loops: int = 1,
    ) -> QSequentialAnimationGroup:
        seq = QSequentialAnimationGroup(self)
        for start, end, ms in keyframes:
            anim = QPropertyAnimation(self._target, prop_name, seq)
            anim.setStartValue(start)
            anim.setEndValue(end)
            anim.setDuration(ms)
            anim.setEasingCurve(QEasingCurve.Type.InOutSine)
            seq.addAnimation(anim)
        seq.setLoopCount(loops)
        return seq

    def _build_animation_for(
        self, state: CharacterState
    ) -> QParallelAnimationGroup | QSequentialAnimationGroup | None:
        # Reduced motion keeps cues ultra-gentle and avoids bouncing/rotation.
        if self._reduced_motion:
            if state == CharacterState.BLINKING:
                return self._prop_seq(b"blinkAmount", [(0.0, 0.35, 160), (0.35, 0.0, 160)])
            if state == CharacterState.SLEEPING:
                return self._prop_seq(b"blinkAmount", [(0.0, 0.25, 1800), (0.25, 0.12, 1800)], loops=-1)
            return self._prop_seq(b"scaleFactor", [(1.0, 1.015, 1400), (1.015, 1.0, 1400)], loops=-1)

        group = QParallelAnimationGroup(self)
        self._reset_transforms()

        if state in (CharacterState.IDLE, CharacterState.WAITING):
            period = 2400 if state == CharacterState.IDLE else 3000
            amp = -2.5 if state == CharacterState.IDLE else -1.5
            group.addAnimation(self._prop_seq(b"bobOffset", [(0.0, amp, period), (amp, 0.0, period)], loops=-1))
            group.addAnimation(self._prop_seq(b"scaleFactor", [(1.0, 1.018, period), (1.018, 1.0, period)], loops=-1))
        elif state == CharacterState.BLINKING:
            group.addAnimation(self._prop_seq(b"blinkAmount", [(0.0, 0.55, 120), (0.55, 0.0, 160)]))
            group.addAnimation(self._prop_seq(b"bobOffset", [(0.0, 1.0, 120), (1.0, 0.0, 160)]))
        elif state == CharacterState.WAVING:
            group.addAnimation(self._prop_seq(b"tiltAngle", [(0.0, -5.0, 220), (-5.0, 5.0, 320), (5.0, -4.0, 280), (-4.0, 0.0, 240)], loops=2))
            group.addAnimation(self._prop_seq(b"bobOffset", [(0.0, -4.0, 260), (-4.0, 0.0, 260)], loops=3))
        elif state == CharacterState.TALKING:
            group.addAnimation(self._prop_seq(b"bobOffset", [(0.0, -3.0, 180), (-3.0, 0.0, 180)], loops=6))
            group.addAnimation(self._prop_seq(b"scaleFactor", [(1.0, 1.022, 180), (1.022, 1.0, 180)], loops=6))
        elif state == CharacterState.WALKING:
            group.addAnimation(self._prop_seq(b"tiltAngle", [(-3.5, 3.5, 240), (3.5, -3.5, 240)], loops=-1))
            group.addAnimation(self._prop_seq(b"bobOffset", [(0.0, -5.0, 120), (-5.0, 0.0, 120)], loops=-1))
        elif state == CharacterState.THINKING:
            group.addAnimation(self._prop_seq(b"tiltAngle", [(0.0, 4.5, 700), (4.5, 3.0, 900), (3.0, 0.0, 700)], loops=-1))
            group.addAnimation(self._prop_seq(b"bobOffset", [(0.0, -1.5, 1100), (-1.5, 0.0, 1100)], loops=-1))
        elif state == CharacterState.HAPPY:
            group.addAnimation(self._prop_seq(b"bobOffset", [(0.0, -8.0, 240), (-8.0, 0.0, 260), (0.0, -5.0, 220), (-5.0, 0.0, 240)]))
            group.addAnimation(self._prop_seq(b"scaleFactor", [(1.0, 1.04, 240), (1.04, 1.0, 260)]))
        elif state == CharacterState.EXCITED:
            group.addAnimation(self._prop_seq(b"bobOffset", [(0.0, -11.0, 170), (-11.0, 0.0, 190)], loops=3))
            group.addAnimation(self._prop_seq(b"scaleFactor", [(1.0, 1.055, 170), (1.055, 1.0, 190)], loops=3))
        elif state == CharacterState.PLAYFULLY_ANGRY:
            group.addAnimation(self._prop_seq(b"tiltAngle", [(0.0, -4.5, 90), (-4.5, 4.5, 120), (4.5, -3.5, 110), (-3.5, 2.5, 100), (2.5, 0.0, 100)]))
            group.addAnimation(self._prop_seq(b"scaleFactor", [(1.0, 1.03, 200), (1.03, 1.0, 320)]))
        elif state == CharacterState.CONCERNED:
            group.addAnimation(self._prop_seq(b"tiltAngle", [(0.0, -3.0, 420), (-3.0, -1.5, 650), (-1.5, 0.0, 420)]))
            group.addAnimation(self._prop_seq(b"bobOffset", [(0.0, 3.0, 420), (3.0, 0.0, 420)]))
        elif state == CharacterState.DISAPPOINTED:
            group.addAnimation(self._prop_seq(b"bobOffset", [(0.0, 5.0, 520), (5.0, 5.0, 700), (5.0, 0.0, 520)]))
            group.addAnimation(self._prop_seq(b"scaleFactor", [(1.0, 0.96, 520), (0.96, 1.0, 520)]))
        elif state == CharacterState.CELEBRATING:
            group.addAnimation(self._prop_seq(b"bobOffset", [(0.0, -12.0, 190), (-12.0, 0.0, 210)], loops=3))
            group.addAnimation(self._prop_seq(b"tiltAngle", [(0.0, -6.0, 180), (-6.0, 6.0, 260), (6.0, -5.0, 240), (-5.0, 0.0, 190)]))
            group.addAnimation(self._prop_seq(b"scaleFactor", [(1.0, 1.06, 210), (1.06, 1.0, 210)], loops=3))
        elif state == CharacterState.SLEEPING:
            group.addAnimation(self._prop_seq(b"tiltAngle", [(0.0, 2.5, 2200), (2.5, -1.0, 2200), (-1.0, 0.0, 2200)], loops=-1))
            group.addAnimation(self._prop_seq(b"blinkAmount", [(0.0, 0.32, 1800), (0.32, 0.18, 1800)], loops=-1))
        return group


def _default_return_ms(state: CharacterState) -> int:
    return {
        CharacterState.BLINKING: 450,
        CharacterState.WAVING: 2200,
        CharacterState.TALKING: 2300,
        CharacterState.HAPPY: 1600,
        CharacterState.EXCITED: 1700,
        CharacterState.PLAYFULLY_ANGRY: 1400,
        CharacterState.CONCERNED: 1900,
        CharacterState.DISAPPOINTED: 2000,
        CharacterState.CELEBRATING: 2000,
    }.get(state, 1800)
