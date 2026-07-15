# Builds dist\KeyPad.exe as a standalone, admin-elevating executable.
# Run from the KeyPad project root with the venv already set up.
$ErrorActionPreference = "Stop"

$venvPython = ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    throw "venv not found. Run: python -m venv .venv; .venv\Scripts\pip install -r requirements.txt"
}

& $venvPython -m PyInstaller `
    --name KeyPad `
    --onefile `
    --noconsole `
    --manifest keypad.manifest `
    --add-data "profiles;profiles" `
    --add-data ".venv\Lib\site-packages\vgamepad\win\vigem\client\x64\ViGEmClient.dll;vgamepad/win/vigem/client/x64" `
    --add-data ".venv\Lib\site-packages\vgamepad\win\vigem\client\x86\ViGEmClient.dll;vgamepad/win/vigem/client/x86" `
    main.py

Write-Output "Built: dist\KeyPad.exe"
