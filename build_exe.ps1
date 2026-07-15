# Builds dist\KeyPad\KeyPad.exe as an admin-elevating executable folder.
# Run from the KeyPad project root with the venv already set up.
#
# Uses --onedir (not --onefile): onefile self-extracts to a temp folder at
# runtime, which is a pattern both antivirus engines and third-party DLL
# injectors (e.g. game-crack loaders that hook every new process) scrutinize
# heavily and sometimes crash into. --onedir avoids that runtime extraction
# step entirely, at the cost of shipping a folder instead of a single file.
$ErrorActionPreference = "Stop"

$venvPython = ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    throw "venv not found. Run: python -m venv .venv; .venv\Scripts\pip install -r requirements.txt"
}

& $venvPython -m PyInstaller `
    --name KeyPad `
    --onedir `
    --noconsole `
    --manifest keypad.manifest `
    --add-data "profiles;profiles" `
    --add-data ".venv\Lib\site-packages\vgamepad\win\vigem\client\x64\ViGEmClient.dll;vgamepad/win/vigem/client/x64" `
    --add-data ".venv\Lib\site-packages\vgamepad\win\vigem\client\x86\ViGEmClient.dll;vgamepad/win/vigem/client/x86" `
    main.py

Write-Output "Built: dist\KeyPad\KeyPad.exe (zip the dist\KeyPad folder to share it)"
