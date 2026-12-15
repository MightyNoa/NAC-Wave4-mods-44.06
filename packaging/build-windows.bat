@echo off
rem Build the Windows app (single .exe) from this repo. Run on Windows.
rem Double-click this file. Output lands in ..\dist\NAC-Wave4-Mods.exe
cd /d "%~dp0.."

echo ^>^> Installing PyInstaller (one-time)...
python -m pip install --upgrade pyinstaller
if %errorlevel% neq 0 (
  echo.
  echo Python 3 is required. Install it from https://www.python.org/downloads/
  echo ^(tick "Add python.exe to PATH"^), then run this again.
  pause & exit /b 1
)

echo ^>^> Building NAC-Wave4-Mods.exe ...
python -m PyInstaller --noconfirm --clean --windowed --onefile --name "NAC-Wave4-Mods" ^
  --add-data "carplay\patch.py;carplay" ^
  --add-data "androidauto\patch.py;androidauto" ^
  --add-data "sidebar\sidebar-patch.py;sidebar" ^
  --add-data "autostart\01-autostart.py;autostart" ^
  --add-data "speedtouch\speedtouch-patch.py;speedtouch" ^
  --add-data "debloat\debloat-patch.py;debloat" ^
  nac-mods-app.py

echo.
echo ^>^> Done:  dist\NAC-Wave4-Mods.exe
echo The .exe is not code-signed, so Windows SmartScreen may warn the first time:
echo click "More info" -^> "Run anyway".
pause
