"""Hooks the keyboard, dispatches mapped keys to the virtual pad, and runs the
analog-smoothing tick loop."""
from __future__ import annotations

import threading
import time

import keyboard

from keypad.gamepad import VirtualPad
from keypad.mapping import AXIS_TARGETS, BUTTON_TARGETS, TRIGGER_TARGETS, ControllerTarget, Profile
from keypad.smoothing import AxisSmoother

TICK_HZ = 120


class RemapEngine:
    """Owns the keyboard hook, the virtual pad, and the smoothing tick thread."""

    def __init__(self) -> None:
        self._pad: VirtualPad | None = None
        self._smoother = AxisSmoother()
        self._key_map: dict[str, ControllerTarget] = {}
        self._suppress = True
        self._running = False
        self._hook_handle = None
        self._tick_thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()

    @property
    def running(self) -> bool:
        return self._running

    def start(self, profile: Profile) -> None:
        if self._running:
            return
        self._pad = VirtualPad()
        self._key_map = {m.key: m.target for m in profile.mappings}
        self._suppress = profile.suppress
        self._smoother.reset()

        self._stop_event.clear()
        self._hook_handle = keyboard.hook(self._on_event, suppress=self._suppress)
        self._tick_thread = threading.Thread(target=self._tick_loop, daemon=True)
        self._tick_thread.start()
        self._running = True

    def stop(self) -> None:
        if not self._running:
            return
        self._running = False
        self._stop_event.set()
        if self._tick_thread is not None:
            self._tick_thread.join(timeout=1.0)
            self._tick_thread = None
        if self._hook_handle is not None:
            keyboard.unhook(self._hook_handle)
            self._hook_handle = None
        if self._pad is not None:
            self._pad.reset()
            self._pad = None
        self._smoother.reset()

    def _on_event(self, event: keyboard.KeyboardEvent) -> bool:
        target = self._key_map.get(event.name)
        if target is None:
            return True  # not mapped: let it pass through

        pressed = event.event_type == keyboard.KEY_DOWN
        with self._lock:
            if self._pad is None:
                return True
            if target in BUTTON_TARGETS:
                self._pad.set_button(target, pressed)
            elif target in TRIGGER_TARGETS:
                self._pad.set_trigger(target, pressed)
            elif target in AXIS_TARGETS:
                self._smoother.set_direction(target, pressed)
        return not self._suppress

    def _tick_loop(self) -> None:
        interval = 1.0 / TICK_HZ
        last = time.perf_counter()
        while not self._stop_event.wait(interval):
            now = time.perf_counter()
            dt = now - last
            last = now
            with self._lock:
                if self._pad is None:
                    continue
                self._smoother.tick(dt)
                lx, ly = self._smoother.left_stick()
                rx, ry = self._smoother.right_stick()
                self._pad.set_left_stick(lx, ly)
                self._pad.set_right_stick(rx, ry)
                self._pad.commit()
