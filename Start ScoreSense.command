#!/bin/bash
# Double-click this file on your Mac. First time it sets everything up, then it opens the app.
cd "$(dirname "$0")" || exit 1

# Prefer Python 3.11 (from python.org), otherwise whatever python3 is there.
PY=$(command -v python3.11 || command -v python3)
if [ -z "$PY" ]; then
  echo "Python is missing. Install Python 3.11 from python.org, then double-click this file again."
  read -r -p "Press Enter to close"; exit 1
fi

[ -d .venv ] || "$PY" -m venv .venv || { read -r -p "Could not make .venv. Press Enter"; exit 1; }
source .venv/bin/activate

pip install -q -r requirements.txt || {
  echo "Install failed. Copy the error above and send it to Claude."
  read -r -p "Press Enter to close"; exit 1; }

streamlit run app.py
