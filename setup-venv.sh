#!/usr/bin/env bash
# setup-venv.sh — (re)build .venv with everything Audio Transcriber needs.
# Safe to re-run: use it after a system Python upgrade breaks the old .venv.
# The ML stack is large (about 1–2 GB, mostly torch); it downloads once.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
PYTHON="${PYTHON:-python3}"
echo "Building .venv with $("$PYTHON" --version) …"
rm -rf .venv
"$PYTHON" -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt
touch .venv/.requirements-installed
echo "Done."
