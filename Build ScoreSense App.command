#!/bin/bash
# Builds ScoreSense.app and ScoreSense.dmg on THIS Mac, then installs the app. Run once (10 to 15 minutes, about 600 MB of downloads).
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

say "2/6 Downloading build tools and the browser engine (about 600 MB, you will see a lot of text, that is normal)"
"$PY" -m venv .buildenv && . .buildenv/bin/activate || fail "Could not create the build folder."
pip install --upgrade pip && pip install -r requirements-app.txt || fail "Download failed. Check your internet and run again."

say "3/6 Drawing the icon"
python tools/make_icon.py || fail "Icon step failed."

say "4/6 Packaging the app (the slow part, 5 to 10 minutes)"
python tools/freeze.py || fail "Packaging failed."
[ -d dist/ScoreSense.app ] || fail "The app was not created."

say "5/6 Checking the app starts before installing it"
export SCORESENSE_DB="$(mktemp -d)/check.db"
dist/ScoreSense.app/Contents/MacOS/ScoreSense --serve 8697 >/tmp/scoresense-check.log 2>&1 &
CHECK=$!
OK=""
for _ in $(seq 1 60); do
  [ "$(curl -s --max-time 2 http://127.0.0.1:8697/_stcore/health)" = "ok" ] && { OK=1; break; }
  sleep 1
done
kill "$CHECK" 2>/dev/null
[ -n "$OK" ] || fail "The packaged app did not start. Log: /tmp/scoresense-check.log"
echo "Server check passed."
unset SCORESENSE_DB

say "6/6 Installing"
DEST=/Applications
[ -w "$DEST" ] || { DEST="$HOME/Applications"; mkdir -p "$DEST"; }
rm -rf "$DEST/ScoreSense.app" && cp -R dist/ScoreSense.app "$DEST/" || fail "Could not copy the app to $DEST."
STAGE="$(mktemp -d)"; cp -R dist/ScoreSense.app "$STAGE/"; ln -s /Applications "$STAGE/Applications"
hdiutil create -quiet -volname ScoreSense -srcfolder "$STAGE" -ov -format UDZO "$HOME/Desktop/ScoreSense.dmg" \
  && echo "Installer disk image saved on your Desktop: ScoreSense.dmg"

echo; echo "DONE. ScoreSense is installed in $DEST. Opening it now."
open "$DEST/ScoreSense.app"
sleep 3
