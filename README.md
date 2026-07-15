# KeyPad

Remap keyboard keys to act as Xbox 360 (XInput) controller input on Windows. Lets
keyboard-only setups play games that expect a gamepad.

## Setup

1. Install Python 3.10+ and create a venv:
   ```powershell
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. **ViGEmBus driver**: `vgamepad` needs the [ViGEmBus](https://github.com/ViGEm/ViGEmBus)
   driver to create a virtual Xbox 360 controller. `pip install vgamepad` runs a bundled
   installer automatically on first install — accept the UAC prompt. A reboot may be
   required the first time.
3. **Run as Administrator.** Key suppression (blocking a mapped key from also reaching
   the game) uses a low-level Windows keyboard hook that requires elevation. Without
   Administrator, KeyPad still runs but mapped keys will pass through to the foreground
   app as well as driving the virtual pad.

```powershell
python main.py
```

## Usage

- **Add mapping...** — press a key, then pick which controller button/stick-direction
  it should drive.
- **Profile** — save/load named mapping sets under `profiles/*.json`.
- **Start / Stop** — toggles the remap engine. The same action is bound to the global
  hotkey shown at the bottom of the window (default **F9**), which works even when
  KeyPad isn't focused.
- WASD-style keys mapped to `LSTICK_*` / `RSTICK_*` targets ramp the analog stick to
  full deflection over ~80ms instead of snapping instantly, so movement feels analog.

## Verifying the virtual pad

With KeyPad running and started, open Windows' **`joy.cpl`** (Set up USB game
controllers) — an "Xbox 360 Controller for Windows" should appear. Open its properties
to watch buttons/sticks react to your mapped keys.

## Packaging to .exe (for sharing)

```powershell
.\build_exe.ps1
```

Produces `dist\KeyPad.exe` — a single self-contained file you can send to someone else.
It has an embedded manifest that makes Windows prompt for Administrator automatically
when double-clicked (needed for key suppression). The recipient still needs to install
the [ViGEmBus driver](https://github.com/ViGEm/ViGEmBus/releases) once (a small signed
installer) before KeyPad can create a virtual controller.

Don't build with a bare `pyinstaller ... main.py` command — `vgamepad` loads its
`ViGEmClient.dll` via a runtime `ctypes.CDLL()` path that PyInstaller's static analysis
doesn't detect, so the DLL must be added explicitly (see `build_exe.ps1`) or the exe
fails at startup with `FileNotFoundError: Could not find module '...\\_MEI*\\vgame...'`.

First launch seeds `profiles\default.json` next to the exe from the bundled copy, then
all profile saves/loads happen in that folder (not inside the temp extraction dir,
which PyInstaller wipes between runs).
