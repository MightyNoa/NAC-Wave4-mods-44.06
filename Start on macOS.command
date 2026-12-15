#!/bin/bash
# Double-click to start the NAC mods app on macOS.
cd "$(dirname "$0")" || exit 1
if command -v python3 >/dev/null 2>&1; then
  exec python3 nac-mods-app.py
else
  echo "Python 3 is not installed."
  echo "Install it from https://www.python.org/downloads/ (or run: xcode-select --install),"
  echo "then double-click this file again."
  read -r -p "Press Enter to close..."
fi
