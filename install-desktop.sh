#!/usr/bin/env bash
# install-desktop.sh — add Audio Transcriber to your app grid (this user only, no sudo).
#   ./install-desktop.sh           install or update
#   ./install-desktop.sh --remove  uninstall the launcher (your transcripts are kept)
set -euo pipefail
HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
ID=io.github.mnavas.AudioTranscriber
APPS="$HOME/.local/share/applications"
ICONS="$HOME/.local/share/icons/hicolor/scalable/apps"

if [ "${1:-}" = "--remove" ]; then
    rm -f "$APPS/$ID.desktop" "$ICONS/$ID.svg"
    update-desktop-database "$APPS" 2>/dev/null || true
    echo "Removed the Audio Transcriber launcher. Transcripts in ~/.local/share/audio-transcriber are kept."
    exit 0
fi

if ! "$HERE/.venv/bin/python" -c "import PySide6.QtMultimedia, faster_whisper" >/dev/null 2>&1; then
    "$HERE/setup-venv.sh"
fi

mkdir -p "$APPS" "$ICONS"
cp "$HERE/assets/$ID.svg" "$ICONS/$ID.svg"
cat > "$APPS/$ID.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Audio Transcriber
GenericName=Transcription
Comment=Transcribe conversations offline, with speaker labels
Exec="$HERE/run.sh" %F
Icon=$ID
Terminal=false
Categories=AudioVideo;Audio;
MimeType=audio/mpeg;audio/x-wav;audio/wav;audio/flac;audio/ogg;audio/mp4;audio/x-m4a;audio/aac;audio/opus;video/mp4;video/x-matroska;video/webm;video/quicktime;
Keywords=transcribe;transcription;speech;subtitles;whisper;meeting;interview;
StartupWMClass=$ID
DESK
update-desktop-database "$APPS" 2>/dev/null || true
gtk-update-icon-cache -q "$HOME/.local/share/icons/hicolor" 2>/dev/null || true
echo "Installed: look for “Audio Transcriber” in your app grid."
command -v ffmpeg >/dev/null || echo "Missing: ffmpeg — install it with: sudo apt install ffmpeg"
