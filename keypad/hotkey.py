"""Registers a global hotkey (default F9) that toggles remap engine start/stop."""
from __future__ import annotations

from typing import Callable

import keyboard


class GlobalToggle:
    """Wraps keyboard.add_hotkey so the GUI's toggle callback also fires from anywhere."""

    def __init__(self) -> None:
        self._hotkey = None
        self._registered: str | None = None

    def register(self, hotkey: str, callback: Callable[[], None]) -> None:
        self.unregister()
        self._hotkey = keyboard.add_hotkey(hotkey, callback, suppress=False)
        self._registered = hotkey

    def unregister(self) -> None:
        if self._hotkey is not None:
            keyboard.remove_hotkey(self._hotkey)
            self._hotkey = None
            self._registered = None

    @property
    def current(self) -> str | None:
        return self._registered
