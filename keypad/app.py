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
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Add mapping")
        self.captured_key: str | None = None

        layout = QVBoxLayout(self)
        self._label = QLabel("Press a key...")
        layout.addWidget(self._label)

        self._target_combo = QComboBox()
        self._target_combo.addItems([t.value for t in ControllerTarget])
        self._target_combo.setEnabled(False)
        layout.addWidget(self._target_combo)

        buttons = QHBoxLayout()
        self._ok_button = QPushButton("Add")
        self._ok_button.setEnabled(False)
        self._ok_button.clicked.connect(self.accept)
        cancel_button = QPushButton("Cancel")
        cancel_button.clicked.connect(self.reject)
        buttons.addWidget(self._ok_button)
        buttons.addWidget(cancel_button)
        layout.addLayout(buttons)

        self._thread = KeyCaptureThread()
        self._thread.captured.connect(self._on_captured)
        self._thread.start()

    def _on_captured(self, key_name: str) -> None:
        self.captured_key = key_name
        self._label.setText(f"Captured: {key_name}")
        self._target_combo.setEnabled(True)
        self._ok_button.setEnabled(True)

    def selected_target(self) -> ControllerTarget:
        return ControllerTarget(self._target_combo.currentText())

    def closeEvent(self, event) -> None:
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
        self._table.setHorizontalHeaderLabels(["Key", "Controller Target"])
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectRows)
        layout.addWidget(self._table)

        mapping_row = QHBoxLayout()
        add_button = QPushButton("Add mapping...")
        add_button.clicked.connect(self._add_mapping)
        remove_button = QPushButton("Remove selected")
        remove_button.clicked.connect(self._remove_selected)
        mapping_row.addWidget(add_button)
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
        self._table.setItem(row, 1, QTableWidgetItem(mapping.target.value))

    def _add_mapping(self) -> None:
        dialog = CaptureKeyDialog(self)
        if dialog.exec() == QDialog.Accepted and dialog.captured_key:
            target = dialog.selected_target()
            self._profile.mappings = [
                m for m in self._profile.mappings if m.key != dialog.captured_key
            ]
            self._profile.mappings.append(KeyMapping(key=dialog.captured_key, target=target))
            self._refresh_table()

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
