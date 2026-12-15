@echo off
rem Double-click to start the NAC mods app on Windows.
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py "%~dp0nac-mods-app.py"
) else (
  python "%~dp0nac-mods-app.py"
)
if %errorlevel% neq 0 (
  echo.
  echo Could not start. Install Python 3 from https://www.python.org/downloads/
  echo ^(tick "Add python.exe to PATH" during setup^), then double-click this file again.
  pause
)
