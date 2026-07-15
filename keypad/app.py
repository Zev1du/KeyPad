"""PySide6 main window: mapping table, capture dialog, profile bar, start/stop."""
from __future__ import annotations

import ctypes
import sys
from pathlib import Path

import keyboard
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from keypad.engine import RemapEngine
from keypad.hotkey import GlobalToggle
from keypad.mapping import ControllerTarget, KeyMapping, Profile

# Human-readable labels for the controller-target dropdown. Display-only: the stored
# value is always the ControllerTarget enum, so profiles stay unchanged. Ordered so the
# dropdown groups face buttons, bumpers/triggers, dpad, then sticks.
TARGET_LABELS: dict[ControllerTarget, str] = {
    ControllerTarget.A: "A button",
    ControllerTarget.B: "B button",
    ControllerTarget.X: "X button",
    ControllerTarget.Y: "Y button",
    ControllerTarget.LB: "Left bumper (LB)",
    ControllerTarget.RB: "Right bumper (RB)",
    ControllerTarget.LT: "Left trigger (LT)",
    ControllerTarget.RT: "Right trigger (RT)",
    ControllerTarget.LS: "Left stick click (LS)",
    ControllerTarget.RS: "Right stick click (RS)",
    ControllerTarget.BACK: "Back / View",
    ControllerTarget.START: "Start / Menu",
    ControllerTarget.GUIDE: "Guide (Xbox button)",
    ControllerTarget.DPAD_UP: "D-pad - up",
    ControllerTarget.DPAD_DOWN: "D-pad - down",
    ControllerTarget.DPAD_LEFT: "D-pad - left",
    ControllerTarget.DPAD_RIGHT: "D-pad - right",
    ControllerTarget.LSTICK_UP: "Left stick - up",
    ControllerTarget.LSTICK_DOWN: "Left stick - down",
    ControllerTarget.LSTICK_LEFT: "Left stick - left",
    ControllerTarget.LSTICK_RIGHT: "Left stick - right",
    ControllerTarget.RSTICK_UP: "Right stick - up",
    ControllerTarget.RSTICK_DOWN: "Right stick - down",
    ControllerTarget.RSTICK_LEFT: "Right stick - left",
    ControllerTarget.RSTICK_RIGHT: "Right stick - right",
}
# Reverse lookup: label text -> ControllerTarget.
LABEL_TO_TARGET: dict[str, ControllerTarget] = {v: k for k, v in TARGET_LABELS.items()}


def _app_dir() -> Path:
    """Directory the exe/script lives in, so profiles persist next to it (not in
    PyInstaller's temp extraction folder, which is wiped between runs)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def _bundled_dir() -> Path:
    """Read-only resources shipped inside the frozen exe (PyInstaller --add-data)."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", _app_dir()))
    return Path(__file__).resolve().parent.parent


PROFILES_DIR = _app_dir() / "profiles"
BUNDLED_PROFILES_DIR = _bundled_dir() / "profiles"
DEFAULT_PROFILE_NAME = "default"


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


class KeyCaptureThread(QThread):
    """Waits for the next key press off the UI thread, then reports its name."""

    captured = Signal(str)

    def run(self) -> None:
        event = keyboard.read_event(suppress=False)
        while event.event_type != keyboard.KEY_DOWN:
            event = keyboard.read_event(suppress=False)
        self.captured.emit(event.name)


class CaptureKeyDialog(QDialog):
    """Add or edit one key -> controller-target mapping.

    The controller-target dropdown is enabled from the start (no physical controller
    needed - you just pick from the list). Key binding is on-demand via a "Press a key"
    button. In edit mode both fields are prefilled, so OK is enabled immediately.
    """

    def __init__(
        self,
        parent=None,
        initial_key: str | None = None,
        initial_target: ControllerTarget | None = None,
    ) -> None:
        super().__init__(parent)
        editing = initial_key is not None
        self.setWindowTitle("Edit mapping" if editing else "Add mapping")
        self.captured_key: str | None = initial_key
        self._thread: KeyCaptureThread | None = None

        layout = QVBoxLayout(self)

        # --- Controller target (always visible + enabled) ---
        layout.addWidget(QLabel("Controller input:"))
        self._target_combo = QComboBox()
        self._target_combo.addItems(list(TARGET_LABELS.values()))
        if initial_target is not None:
            self._target_combo.setCurrentText(TARGET_LABELS[initial_target])
        layout.addWidget(self._target_combo)

        # --- Keyboard key (bind on demand) ---
        layout.addWidget(QLabel("Keyboard key:"))
        key_row = QHBoxLayout()
        self._key_label = QLabel(initial_key if initial_key else "(none)")
        self._capture_button = QPushButton("Press a key...")
        self._capture_button.clicked.connect(self._start_capture)
        key_row.addWidget(self._key_label, stretch=1)
        key_row.addWidget(self._capture_button)
        layout.addLayout(key_row)

        # --- OK / Cancel ---
        buttons = QHBoxLayout()
        self._ok_button = QPushButton("Save" if editing else "Add")
        self._ok_button.setEnabled(self.captured_key is not None)
        self._ok_button.clicked.connect(self.accept)
        cancel_button = QPushButton("Cancel")
        cancel_button.clicked.connect(self.reject)
        buttons.addWidget(self._ok_button)
        buttons.addWidget(cancel_button)
        layout.addLayout(buttons)

    def _start_capture(self) -> None:
        self._capture_button.setEnabled(False)
        self._key_label.setText("Press any key...")
        self._thread = KeyCaptureThread()
        self._thread.captured.connect(self._on_captured)
        self._thread.start()

    def _on_captured(self, key_name: str) -> None:
        self.captured_key = key_name
        self._key_label.setText(key_name)
        self._capture_button.setEnabled(True)
        self._ok_button.setEnabled(True)

    def selected_target(self) -> ControllerTarget:
        return LABEL_TO_TARGET[self._target_combo.currentText()]

    def closeEvent(self, event) -> None:
        if self._thread is not None:
            self._thread.wait(50)
        super().closeEvent(event)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("KeyPad - Keyboard to Controller")
        self.resize(560, 480)

        self._engine = RemapEngine()
        self._toggle = GlobalToggle()
        self._profile = self._load_startup_profile()

        self._build_ui()
        self._refresh_table()
        self._refresh_profile_combo()
        self._toggle.register(self._profile.toggle_hotkey, self._toggle_running)

        if not is_admin():
            QMessageBox.warning(
                self,
                "Not running as Administrator",
                "KeyPad is not elevated. Key suppression (blocking mapped keys from "
                "reaching games) requires Administrator privileges. Mapped keys will "
                "still be sent to the game unless you restart KeyPad as Administrator.",
            )

    # ---- UI construction -------------------------------------------------

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        profile_row = QHBoxLayout()
        profile_row.addWidget(QLabel("Profile:"))
        self._profile_combo = QComboBox()
        self._profile_combo.currentTextChanged.connect(self._on_profile_selected)
        profile_row.addWidget(self._profile_combo, stretch=1)

        new_button = QPushButton("New")
        new_button.clicked.connect(self._new_profile)
        save_button = QPushButton("Save")
        save_button.clicked.connect(self._save_profile)
        profile_row.addWidget(new_button)
        profile_row.addWidget(save_button)
        layout.addLayout(profile_row)

        self._table = QTableWidget(0, 2)
        self._table.setHorizontalHeaderLabels(["Key", "Controller Input"])
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._table.cellDoubleClicked.connect(self._edit_mapping)
        layout.addWidget(self._table)

        hint_row = QLabel("Double-click a row to change its key or controller input.")
        layout.addWidget(hint_row)

        mapping_row = QHBoxLayout()
        add_button = QPushButton("Add mapping...")
        add_button.clicked.connect(self._add_mapping)
        edit_button = QPushButton("Edit selected...")
        edit_button.clicked.connect(self._edit_selected)
        remove_button = QPushButton("Remove selected")
        remove_button.clicked.connect(self._remove_selected)
        mapping_row.addWidget(add_button)
        mapping_row.addWidget(edit_button)
        mapping_row.addWidget(remove_button)
        layout.addLayout(mapping_row)

        control_row = QHBoxLayout()
        self._status_label = QLabel("Stopped")
        self._start_stop_button = QPushButton("Start")
        self._start_stop_button.clicked.connect(self._toggle_running)
        control_row.addWidget(self._status_label, stretch=1)
        control_row.addWidget(self._start_stop_button)
        layout.addLayout(control_row)

        hint = QLabel(f"Global toggle hotkey: {self._profile.toggle_hotkey.upper()}")
        hint.setAlignment(Qt.AlignRight)
        layout.addWidget(hint)

    # ---- Profile handling ---------------------------------------------

    def _load_startup_profile(self) -> Profile:
        default_path = PROFILES_DIR / f"{DEFAULT_PROFILE_NAME}.json"
        if not default_path.exists():
            bundled_path = BUNDLED_PROFILES_DIR / f"{DEFAULT_PROFILE_NAME}.json"
            if bundled_path.exists():
                PROFILES_DIR.mkdir(parents=True, exist_ok=True)
                default_path.write_text(bundled_path.read_text(encoding="utf-8"), encoding="utf-8")
        if default_path.exists():
            return Profile.load(default_path)
        return Profile(name=DEFAULT_PROFILE_NAME)

    def _refresh_profile_combo(self) -> None:
        self._profile_combo.blockSignals(True)
        self._profile_combo.clear()
        names = Profile.list_profiles(PROFILES_DIR)
        if self._profile.name not in names:
            names.append(self._profile.name)
        self._profile_combo.addItems(sorted(names))
        self._profile_combo.setCurrentText(self._profile.name)
        self._profile_combo.blockSignals(False)

    def _on_profile_selected(self, name: str) -> None:
        if not name or name == self._profile.name:
            return
        path = PROFILES_DIR / f"{name}.json"
        if path.exists():
            self._profile = Profile.load(path)
            self._refresh_table()
            self._toggle.register(self._profile.toggle_hotkey, self._toggle_running)

    def _new_profile(self) -> None:
        name, ok = QInputDialog.getText(self, "New profile", "Profile name:")
        if ok and name.strip():
            self._profile = Profile(name=name.strip())
            self._refresh_table()
            self._refresh_profile_combo()

    def _save_profile(self) -> None:
        self._profile.save(PROFILES_DIR)
        self._refresh_profile_combo()
        QMessageBox.information(self, "Saved", f"Profile '{self._profile.name}' saved.")

    # ---- Mapping table ---------------------------------------------------

    def _refresh_table(self) -> None:
        self._table.setRowCount(0)
        for mapping in self._profile.mappings:
            self._append_row(mapping)

    def _append_row(self, mapping: KeyMapping) -> None:
        row = self._table.rowCount()
        self._table.insertRow(row)
        self._table.setItem(row, 0, QTableWidgetItem(mapping.key))
        label = TARGET_LABELS.get(mapping.target, mapping.target.value)
        self._table.setItem(row, 1, QTableWidgetItem(label))

    def _set_mapping(self, key: str, target: ControllerTarget, replacing_key: str | None = None) -> None:
        """Insert/replace a mapping, keeping keys unique. In edit mode (`replacing_key`
        given) the mapping keeps its original row position; any other row that already
        uses the new key is removed so keys stay unique."""
        new = KeyMapping(key=key, target=target)
        mappings = self._profile.mappings

        if replacing_key is not None:
            # Drop any *other* row that collides with the new key, then overwrite in place.
            result = []
            placed = False
            for m in mappings:
                if m.key == replacing_key:
                    result.append(new)  # overwrite this row's slot
                    placed = True
                elif m.key == key:
                    continue  # collision with a different row -> drop it
                else:
                    result.append(m)
            if not placed:  # original row vanished somehow; append as fallback
                result.append(new)
            self._profile.mappings = result
        else:
            # Add mode: replace an existing row with the same key, else append.
            self._profile.mappings = [m for m in mappings if m.key != key] + [new]

        self._refresh_table()

    def _add_mapping(self) -> None:
        dialog = CaptureKeyDialog(self)
        if dialog.exec() == QDialog.Accepted and dialog.captured_key:
            self._set_mapping(dialog.captured_key, dialog.selected_target())

    def _edit_mapping(self, row: int, _column: int = 0) -> None:
        if row < 0 or row >= len(self._profile.mappings):
            return
        current = self._profile.mappings[row]
        dialog = CaptureKeyDialog(self, initial_key=current.key, initial_target=current.target)
        if dialog.exec() == QDialog.Accepted and dialog.captured_key:
            self._set_mapping(
                dialog.captured_key, dialog.selected_target(), replacing_key=current.key
            )

    def _edit_selected(self) -> None:
        rows = sorted({idx.row() for idx in self._table.selectedIndexes()})
        if rows:
            self._edit_mapping(rows[0])

    def _remove_selected(self) -> None:
        rows = sorted({idx.row() for idx in self._table.selectedIndexes()}, reverse=True)
        for row in rows:
            key = self._table.item(row, 0).text()
            self._profile.mappings = [m for m in self._profile.mappings if m.key != key]
        self._refresh_table()

    # ---- Start/stop --------------------------------------------------

    def _toggle_running(self) -> None:
        if self._engine.running:
            self._engine.stop()
            self._status_label.setText("Stopped")
            self._start_stop_button.setText("Start")
        else:
            try:
                self._engine.start(self._profile)
            except Exception as exc:
                QMessageBox.critical(self, "Failed to start", str(exc))
                return
            self._status_label.setText("Running")
            self._start_stop_button.setText("Stop")

    def closeEvent(self, event) -> None:
        self._toggle.unregister()
        self._engine.stop()
        super().closeEvent(event)


def run() -> None:
    app = QApplication([])
    window = MainWindow()
    window.show()
    app.exec()
