"""Ramps digital key input toward analog stick deflection over time."""
from __future__ import annotations

from dataclasses import dataclass

from keypad.mapping import ControllerTarget

# Time (seconds) to go from center to full deflection (and back).
DEFAULT_RAMP_TIME = 0.08

_AXIS_SIGN = {
    ControllerTarget.LSTICK_UP: ("left", "y", 1.0),
    ControllerTarget.LSTICK_DOWN: ("left", "y", -1.0),
    ControllerTarget.LSTICK_LEFT: ("left", "x", -1.0),
    ControllerTarget.LSTICK_RIGHT: ("left", "x", 1.0),
    ControllerTarget.RSTICK_UP: ("right", "y", 1.0),
    ControllerTarget.RSTICK_DOWN: ("right", "y", -1.0),
    ControllerTarget.RSTICK_LEFT: ("right", "x", -1.0),
    ControllerTarget.RSTICK_RIGHT: ("right", "x", 1.0),
}


@dataclass
class _Axis:
    current: float = 0.0
    target: float = 0.0


class AxisSmoother:
    """Tracks held-direction state per stick axis and ramps toward the target."""

    def __init__(self, ramp_time: float = DEFAULT_RAMP_TIME) -> None:
        self._ramp_rate = 1.0 / ramp_time if ramp_time > 0 else float("inf")
        self._axes = {
            ("left", "x"): _Axis(),
            ("left", "y"): _Axis(),
            ("right", "x"): _Axis(),
            ("right", "y"): _Axis(),
        }
        # Which directional targets are currently held, per (stick, axis) key.
        self._held: dict[tuple[str, str], set[ControllerTarget]] = {
            key: set() for key in self._axes
        }

    def set_direction(self, target: ControllerTarget, held: bool) -> None:
        entry = _AXIS_SIGN.get(target)
        if entry is None:
            return
        stick, axis, sign = entry
        key = (stick, axis)
        held_set = self._held[key]
        if held:
            held_set.add(target)
        else:
            held_set.discard(target)

        total = sum(_AXIS_SIGN[t][2] for t in held_set)
        self._axes[key].target = max(-1.0, min(1.0, total))

    def tick(self, dt: float) -> None:
        step = self._ramp_rate * dt
        for axis in self._axes.values():
            if axis.current < axis.target:
                axis.current = min(axis.target, axis.current + step)
            elif axis.current > axis.target:
                axis.current = max(axis.target, axis.current - step)

    def left_stick(self) -> tuple[float, float]:
        return _normalize(self._axes[("left", "x")].current, self._axes[("left", "y")].current)

    def right_stick(self) -> tuple[float, float]:
        return _normalize(self._axes[("right", "x")].current, self._axes[("right", "y")].current)

    def reset(self) -> None:
        for axis in self._axes.values():
            axis.current = 0.0
            axis.target = 0.0
        for held_set in self._held.values():
            held_set.clear()


def _normalize(x: float, y: float) -> tuple[float, float]:
    """Scale (x, y) down so its magnitude never exceeds 1 (diagonals stay circular)."""
    magnitude = (x * x + y * y) ** 0.5
    if magnitude <= 1.0:
        return x, y
    return x / magnitude, y / magnitude
