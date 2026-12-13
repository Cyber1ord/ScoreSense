#!/bin/bash
# Builds ProofPick.app and ProofPick.dmg on THIS Mac, then installs the app. Run once (10 to 15 minutes, a few minutes).
cd "$(dirname "$0")" || exit 1
say()  { echo; echo "==> $1"; }
fail() { echo; echo "STOPPED: $1"; echo "Take a screenshot of this window and send it to Claude. Press Enter to close."; read -r; exit 1; }

say "1/6 Looking for Python 3.9 or newer"
PY=""
for c in python3.11 python3.12 python3.13 python3.10 python3.9 python3; do
  p="$(command -v "$c" 2>/dev/null)" || continue
  [ "$p" = "/usr/bin/python3" ] && ! xcode-select -p >/dev/null 2>&1 && continue   # Apple's stub would open an installer
  "$p" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' 2>/dev/null && { PY="$p"; break; }
done
if [ -z "$PY" ]; then open "https://www.python.org/downloads/macos/"; fail "Python is missing. Install it from the page that just opened, then run this again."; fi
echo "Using $PY"

say "2/6 Downloading build tools (a few minutes, you will see a lot of text, that is normal)"
"$PY" -m venv .buildenv && . .buildenv/bin/activate || fail "Could not create the build folder."
pip install --upgrade pip && pip install -r requirements-app.txt || fail "Download failed. Check your internet and run again."

say "3/6 Drawing the icon"
python tools/make_icon.py || fail "Icon step failed."

say "4/6 Packaging the app (the slow part, 5 to 10 minutes)"
python tools/freeze.py || fail "Packaging failed."
[ -d dist/ProofPick.app ] || fail "The app was not created."

say "5/6 Checking the app starts before installing it"
export SCORESENSE_HOME="$(mktemp -d)"
dist/ProofPick.app/Contents/MacOS/ProofPick --selftest 2>&1 | grep -q "SELFTEST OK" || fail "The packaged app did not start."
echo "Start check passed."
unset SCORESENSE_HOME

say "6/6 Installing"
DEST=/Applications
[ -w "$DEST" ] || { DEST="$HOME/Applications"; mkdir -p "$DEST"; }
rm -rf "$DEST/ProofPick.app" && cp -R dist/ProofPick.app "$DEST/" || fail "Could not copy the app to $DEST."
STAGE="$(mktemp -d)"; cp -R dist/ProofPick.app "$STAGE/"; ln -s /Applications "$STAGE/Applications"
hdiutil create -quiet -volname ProofPick -srcfolder "$STAGE" -ov -format UDZO "$HOME/Desktop/ProofPick.dmg" \
  && echo "Installer disk image saved on your Desktop: ProofPick.dmg"

echo; echo "DONE. ProofPick is installed in $DEST. Opening it now."
open "$DEST/ProofPick.app"
sleep 3
