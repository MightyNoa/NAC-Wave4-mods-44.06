#!/bin/bash
# Build the macOS app (.app) and a .dmg from this repo. Run on a Mac.
# Double-click this file, or run it in Terminal. Output lands in ../dist/.
set -e
cd "$(dirname "$0")/.."    # repo root (the folder with nac-mods-app.py)

echo ">> Installing PyInstaller (one-time)..."
python3 -m pip install --upgrade pyinstaller

echo ">> Building NAC Wave 4 Mods.app ..."
python3 -m PyInstaller --noconfirm --clean --windowed --name "NAC Wave 4 Mods" \
  --osx-bundle-identifier nl.mightylabs.nacmods \
  --add-data "carplay/patch.py:carplay" \
  --add-data "androidauto/patch.py:androidauto" \
  --add-data "sidebar/sidebar-patch.py:sidebar" \
  --add-data "autostart/01-autostart.py:autostart" \
  --add-data "speedtouch/speedtouch-patch.py:speedtouch" \
  --add-data "debloat/debloat-patch.py:debloat" \
  nac-mods-app.py

echo ">> Packing NAC-Wave4-Mods-macOS.dmg ..."
rm -f "dist/NAC-Wave4-Mods-macOS.dmg"
hdiutil create -volname "NAC Wave 4 Mods" \
  -srcfolder "dist/NAC Wave 4 Mods.app" -ov -format UDZO \
  "dist/NAC-Wave4-Mods-macOS.dmg"

echo ""
echo ">> Done:"
echo "   App:  dist/NAC Wave 4 Mods.app   (drag into /Applications)"
echo "   DMG:  dist/NAC-Wave4-Mods-macOS.dmg"
echo ""
echo "The app is not code-signed, so the first time macOS will warn: right-click"
echo "the app -> Open -> Open. (Signing/notarization needs an Apple Developer account.)"
read -r -p "Press Enter to close..."
