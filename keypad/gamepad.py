"""Wraps vgamepad's VX360Gamepad behind a small, mapping-target-shaped API.

Note: `import vgamepad` connects to the ViGEmBus driver at import time (its module
builds a global `VBUS = VBus()` that calls `vigem_connect`). If the driver isn't
installed that raises immediately, so we import it lazily inside VirtualPad() rather
than at module top-level -- otherwise merely importing this module (which happens at
app startup, before the user clicks Start) would crash the whole app with a raw
traceback instead of a friendly "install ViGEmBus" message.
"""
from __future__ import annotations

from keypad.mapping import ControllerTarget

# Built lazily on first VirtualPad() so that importing this module never touches
# vgamepad / the ViGEmBus driver.
_BUTTON_MAP: dict | None = None


def _build_button_map(vg) -> dict:
    return {
        ControllerTarget.A: vg.XUSB_BUTTON.XUSB_GAMEPAD_A,
        ControllerTarget.B: vg.XUSB_BUTTON.XUSB_GAMEPAD_B,
        ControllerTarget.X: vg.XUSB_BUTTON.XUSB_GAMEPAD_X,
        ControllerTarget.Y: vg.XUSB_BUTTON.XUSB_GAMEPAD_Y,
        ControllerTarget.LB: vg.XUSB_BUTTON.XUSB_GAMEPAD_LEFT_SHOULDER,
        ControllerTarget.RB: vg.XUSB_BUTTON.XUSB_GAMEPAD_RIGHT_SHOULDER,
        ControllerTarget.LS: vg.XUSB_BUTTON.XUSB_GAMEPAD_LEFT_THUMB,
        ControllerTarget.RS: vg.XUSB_BUTTON.XUSB_GAMEPAD_RIGHT_THUMB,
        ControllerTarget.BACK: vg.XUSB_BUTTON.XUSB_GAMEPAD_BACK,
        ControllerTarget.START: vg.XUSB_BUTTON.XUSB_GAMEPAD_START,
        ControllerTarget.GUIDE: vg.XUSB_BUTTON.XUSB_GAMEPAD_GUIDE,
        ControllerTarget.DPAD_UP: vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_UP,
        ControllerTarget.DPAD_DOWN: vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_DOWN,
        ControllerTarget.DPAD_LEFT: vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_LEFT,
        ControllerTarget.DPAD_RIGHT: vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_RIGHT,
    }


class VirtualPadError(RuntimeError):
    """Raised when the ViGEmBus-backed virtual pad can't be created."""


class VirtualPad:
    """Thin wrapper around vgamepad.VX360Gamepad for button/trigger/axis control."""

    def __init__(self) -> None:
        global _BUTTON_MAP
        try:
            import vgamepad as vg  # connects to ViGEmBus at import time (see module docstring)
            if _BUTTON_MAP is None:
                _BUTTON_MAP = _build_button_map(vg)
            self._pad = vg.VX360Gamepad()
        except Exception as exc:  # missing driver -> VIGEM_ERROR_BUS_NOT_FOUND / OSError
            raise VirtualPadError(
                "Could not connect to the virtual controller driver (ViGEmBus).\n\n"
                "Please install ViGEmBus, then restart KeyPad:\n"
                "https://github.com/ViGEm/ViGEmBus/releases"
            ) from exc

    def set_button(self, target: ControllerTarget, pressed: bool) -> None:
        button = _BUTTON_MAP.get(target)
        if button is None:
            return
        if pressed:
            self._pad.press_button(button)
        else:
            self._pad.release_button(button)

    def set_trigger(self, target: ControllerTarget, pressed: bool) -> None:
        value = 255 if pressed else 0
        if target is ControllerTarget.LT:
            self._pad.left_trigger(value=value)
        elif target is ControllerTarget.RT:
            self._pad.right_trigger(value=value)

    def set_left_stick(self, x: float, y: float) -> None:
        self._pad.left_joystick_float(x_value_float=_clamp(x), y_value_float=_clamp(y))

    def set_right_stick(self, x: float, y: float) -> None:
        self._pad.right_joystick_float(x_value_float=_clamp(x), y_value_float=_clamp(y))

    def commit(self) -> None:
        self._pad.update()

    def reset(self) -> None:
        self._pad.reset()
        self._pad.update()


def _clamp(value: float) -> float:
    return max(-1.0, min(1.0, value))
