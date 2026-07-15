"""Data model for key -> controller-target mappings and profiles."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class ControllerTarget(Enum):
    # Face buttons
    A = "A"
    B = "B"
    X = "X"
    Y = "Y"
    # Bumpers / triggers
    LB = "LB"
    RB = "RB"
    LT = "LT"
    RT = "RT"
    # Stick clicks
    LS = "LS"
    RS = "RS"
    # Menu buttons
    BACK = "BACK"
    START = "START"
    GUIDE = "GUIDE"
    # D-pad
    DPAD_UP = "DPAD_UP"
    DPAD_DOWN = "DPAD_DOWN"
    DPAD_LEFT = "DPAD_LEFT"
    DPAD_RIGHT = "DPAD_RIGHT"
    # Left stick as digital directions (smoothed toward full deflection)
    LSTICK_UP = "LSTICK_UP"
    LSTICK_DOWN = "LSTICK_DOWN"
    LSTICK_LEFT = "LSTICK_LEFT"
    LSTICK_RIGHT = "LSTICK_RIGHT"
    # Right stick as digital directions
    RSTICK_UP = "RSTICK_UP"
    RSTICK_DOWN = "RSTICK_DOWN"
    RSTICK_LEFT = "RSTICK_LEFT"
    RSTICK_RIGHT = "RSTICK_RIGHT"


BUTTON_TARGETS = {
    ControllerTarget.A, ControllerTarget.B, ControllerTarget.X, ControllerTarget.Y,
    ControllerTarget.LB, ControllerTarget.RB,
    ControllerTarget.LS, ControllerTarget.RS,
    ControllerTarget.BACK, ControllerTarget.START, ControllerTarget.GUIDE,
    ControllerTarget.DPAD_UP, ControllerTarget.DPAD_DOWN,
    ControllerTarget.DPAD_LEFT, ControllerTarget.DPAD_RIGHT,
}

TRIGGER_TARGETS = {ControllerTarget.LT, ControllerTarget.RT}

AXIS_TARGETS = {
    ControllerTarget.LSTICK_UP, ControllerTarget.LSTICK_DOWN,
    ControllerTarget.LSTICK_LEFT, ControllerTarget.LSTICK_RIGHT,
    ControllerTarget.RSTICK_UP, ControllerTarget.RSTICK_DOWN,
    ControllerTarget.RSTICK_LEFT, ControllerTarget.RSTICK_RIGHT,
}


@dataclass
class KeyMapping:
    key: str
    target: ControllerTarget

    def to_dict(self) -> dict:
        return {"key": self.key, "target": self.target.value}

    @staticmethod
    def from_dict(data: dict) -> "KeyMapping":
        return KeyMapping(key=data["key"], target=ControllerTarget(data["target"]))


@dataclass
class Profile:
    name: str
    mappings: list[KeyMapping] = field(default_factory=list)
    suppress: bool = True
    toggle_hotkey: str = "f9"

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "suppress": self.suppress,
            "toggle_hotkey": self.toggle_hotkey,
            "mappings": [m.to_dict() for m in self.mappings],
        }

    @staticmethod
    def from_dict(data: dict) -> "Profile":
        return Profile(
            name=data["name"],
            suppress=data.get("suppress", True),
            toggle_hotkey=data.get("toggle_hotkey", "f9"),
            mappings=[KeyMapping.from_dict(m) for m in data.get("mappings", [])],
        )

    def save(self, directory: Path) -> Path:
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{self.name}.json"
        path.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        return path

    @staticmethod
    def load(path: Path) -> "Profile":
        data = json.loads(path.read_text(encoding="utf-8"))
        return Profile.from_dict(data)

    @staticmethod
    def list_profiles(directory: Path) -> list[str]:
        if not directory.exists():
            return []
        return sorted(p.stem for p in directory.glob("*.json"))
