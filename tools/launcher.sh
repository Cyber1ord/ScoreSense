#!/bin/bash
# ScoreSense launcher. First run: sets up Python packages. Every run: starts the local server, opens the browser.
RES="$(cd "$(dirname "$0")/../Resources/app" && pwd)"
DATA="${SCORESENSE_HOME:-$HOME/Library/Application Support/ScoreSense}"
LOG="$DATA/log.txt"
PORT=8501
URL="http://localhost:$PORT"
mkdir -p "$DATA"
# Finder starts apps with a very short PATH, so add the usual Python locations
export PATH="/usr/local/bin:/opt/homebrew/bin:/Library/Frameworks/Python.framework/Versions/Current/bin:$PATH"

note() { osascript -e "display notification \"$1\" with title \"ScoreSense\"" >/dev/null 2>&1; }
fail() { osascript -e "display dialog \"$1\" with title \"ScoreSense\" buttons {\"OK\"} default button 1 with icon stop" >/dev/null 2>&1; exit 1; }
up()   { curl -s -o /dev/null --max-time 2 "$URL"; }

if up; then open "$URL"; exit 0; fi   # already running: just show it
note "Starting..."

PY=""
for c in python3.11 python3.12 python3.13 python3.10 python3.9 python3; do
  p="$(command -v "$c" 2>/dev/null)" || continue
  [ "$p" = "/usr/bin/python3" ] && ! xcode-select -p >/dev/null 2>&1 && continue   # Apple's stub would pop up an installer
  "$p" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' 2>/dev/null && { PY="$p"; break; }
done
[ -n "$PY" ] || fail "ScoreSense needs Python 3.9 or newer. Install it from python.org/downloads, then open ScoreSense again."

HASH="$(md5 -q "$RES/requirements.txt" 2>/dev/null || md5sum "$RES/requirements.txt" | cut -d' ' -f1)"
if [ ! -x "$DATA/venv/bin/python" ] || [ "$(cat "$DATA/venv/.stamp" 2>/dev/null)" != "$HASH" ]; then
  note "First-time setup. This takes 2 to 5 minutes. Needs internet."
  { rm -rf "$DATA/venv" && "$PY" -m venv "$DATA/venv" \
    && "$DATA/venv/bin/pip" install -q --upgrade pip \
    && "$DATA/venv/bin/pip" install -q -r "$RES/requirements.txt" \
    && echo "$HASH" > "$DATA/venv/.stamp"; } >>"$LOG" 2>&1 \
    || fail "Setup failed. Check your internet, then open ScoreSense again. Details: $LOG"
fi

cd "$RES" || exit 1
SCORESENSE_DB="$DATA/scoresense.db" nohup "$DATA/venv/bin/python" -m streamlit run app.py \
  --server.headless true --server.address localhost --server.port "$PORT" \
  --browser.gatherUsageStats false >>"$LOG" 2>&1 &

for _ in $(seq 1 60); do up && { open "$URL"; exit 0; }; sleep 1; done
fail "ScoreSense did not start. Details: $LOG"
