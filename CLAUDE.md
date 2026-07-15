# CLAUDE.md — KeyPad

Windows-only Python desktop app that remaps keyboard keys to Xbox 360 (XInput)
controller input via a virtual gamepad (ViGEmBus/`vgamepad`).

## Stack

- `vgamepad` — creates a virtual Xbox 360 pad (needs the ViGEmBus driver installed).
- `keyboard` — low-level Windows keyboard hook (`WH_KEYBOARD_LL`) for capture and
  suppression. **Only** use this library for key capture — do not add `pynput` or
  similar, hooks conflict.
- `PySide6` — GUI.

## Layout

- `keypad/mapping.py` — `ControllerTarget` enum, `KeyMapping`, `Profile` (JSON
  load/save under `profiles/`).
- `keypad/gamepad.py` — `VirtualPad`, thin wrapper over `vg.VX360Gamepad`.
- `keypad/smoothing.py` — `AxisSmoother`, ramps digital key-held state toward full
  stick deflection (~80ms) instead of snapping.
- `keypad/engine.py` — `RemapEngine`: owns the keyboard hook + a ~120Hz tick thread
  that commits smoothed stick values and button state to the pad.
- `keypad/hotkey.py` — global hotkey (default F9) that toggles the engine on/off
  from anywhere, independent of the GUI having focus.
- `keypad/app.py` — PySide6 `MainWindow` + `CaptureKeyDialog`.

## Commands

```powershell
python -m venv .venv; .venv\Scripts\activate; pip install -r requirements.txt
python main.py                 # run as Administrator for key suppression to work
.\build_exe.ps1                # -> dist\KeyPad.exe, standalone + auto-elevating
```

## Conventions

- **Run as Administrator** for testing — suppression silently degrades to pass-through
  otherwise (by design, not a bug).
- Key names come from the `keyboard` library's naming (e.g. `"left ctrl"`, `"esc"`),
  not raw scan codes — match that when editing `profiles/*.json` by hand.
- Keep console output ASCII-safe (Windows cp1252), per repo-wide convention in the
  root `CLAUDE.md`.

## Packaging gotchas (see `build_exe.ps1`)

- `vgamepad` loads `ViGEmClient.dll` via a runtime `ctypes.CDLL(path)` relative to its
  own package location — PyInstaller's static import analysis never sees this, so the
  DLL must be bundled explicitly with `--add-data` at the exact path
  `vgamepad/win/vigem/client/<x64|x86>/ViGEmClient.dll`. Omitting it fails at exe
  startup with `FileNotFoundError` inside `_MEI*\vgame...` — always build via the
  script, not a bare `pyinstaller main.py`.
- `keypad/app.py`'s `PROFILES_DIR` resolves next to `sys.executable` when frozen
  (`sys.frozen`), not next to `__file__` — PyInstaller onefile extracts to a temp dir
  that's wiped every run, so profiles must live beside the exe to persist.
- `keypad.manifest` embeds `requireAdministrator` so a shared exe prompts for elevation
  on double-click without the recipient needing to know to right-click "Run as admin".
