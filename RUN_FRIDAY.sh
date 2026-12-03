#!/usr/bin/env bash
# Friday -- one-click launcher for macOS / Linux.
# 1) Installs the Python packages Friday needs (skips instantly if ready).
# 2) Downloads Friday's Kokoro voice the first time (setup_kokoro_voice.py).
# 3) Starts the floating circle (agent_overlay.py).
set -u
cd "$(dirname "$0")"

PY=python3
if ! command -v "$PY" >/dev/null 2>&1; then
    echo
    echo "  [MISSING] Python 3 is not installed or not on PATH."
    echo "  Get it from https://www.python.org/downloads/ (or your package"
    echo "  manager, e.g.: sudo apt install python3 python3-pip python3-venv)."
    echo
    exit 1
fi

echo "Installing/checking dependencies (one-time startup, ~1-2 min first run)..."
"$PY" -m pip install --quiet -r requirements.txt \
    || echo "  [INFO] Some optional packages may have failed -- Friday still runs without them."

# ready = kokoro-onnx (Python <= 3.14) or sherpa-onnx (3.15+) plus its model
FRIDAY_VOICE_OK=1
"$PY" setup_kokoro_voice.py --check >/dev/null 2>&1 || FRIDAY_VOICE_OK=0
if [ "$FRIDAY_VOICE_OK" = "0" ]; then
    echo
    echo "Setting up Friday's voice: Kokoro, bm_daniel -- one time only..."
    "$PY" setup_kokoro_voice.py --no-play
fi

echo
echo "Starting Friday..."
exec "$PY" agent_overlay.py
