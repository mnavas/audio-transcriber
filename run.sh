#!/usr/bin/env bash
# Launch Audio Transcriber. Builds .venv on first run, rebuilds it if a system
# Python upgrade broke it, and reinstalls deps only when requirements.txt changes.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

STAMP=.venv/.requirements-installed
if ! .venv/bin/python -c "import PySide6.QtMultimedia, faster_whisper" >/dev/null 2>&1; then
    command -v notify-send >/dev/null && notify-send -i io.github.mnavas.AudioTranscriber \
        "Audio Transcriber" "Setting up (one-time download of about 1–2 GB, a few minutes)…" || true
    ./setup-venv.sh
elif [ requirements.txt -nt "$STAMP" ]; then
    .venv/bin/pip install -q -r requirements.txt && touch "$STAMP"
fi

exec .venv/bin/python -m gui.app "$@"
