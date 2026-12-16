# Changelog

All notable changes to Audio Transcriber are recorded here.
Format follows [Keep a Changelog](https://keepachangelog.com/); this project uses
semantic versioning.

## [0.1.0] — 2026-12-16 — Desktop app

### Added
- **New desktop app** (`gui/app.py`), replacing the minimal GUI scaffold:
  - **Adding recordings:** drop recordings or folders, and they're transcribed one
    after another. Each shows its status, a progress bar and an estimate of the time left.
  - **Live transcript:** lines stream in as they're recognised.
  - **Playback:** click a line to play from there; the line being played is highlighted
    and followed. Play/pause, ±5 s skips and 0.75×–2× speed.
  - **Speaker names:** renaming applies everywhere, exports included.
  - **Corrections:** double-click a line to fix its text (marked ✎).
  - **Search** with highlighted matches.
  - **Export** to TXT/SRT/VTT/JSON, or copy all the text.
  - **Options:** language (auto / es / en / ja), accuracy (Fast / Balanced / Best →
    small / medium / large-v3) and speaker labels with an optional number of people.
  - **First-run notices:** the model download and the speaker-label token setup are
    explained when they happen. If speaker labels fail, the transcript is kept and
    "Add speaker labels" runs only that step later.
  - **Saved between runs** in `~/.local/share/audio-transcriber/`.
  - **Interrupted runs:** a run stopped by closing the app comes back as "Stopped",
    ready to start again.
- **Installer like the other apps:** `setup-venv.sh` (CPU-only torch), a
  self-repairing `run.sh`, `install-desktop.sh` (app-grid launcher + icon, `--remove`).
- `Transcript.from_dict`, `audio.read_wav`; pipeline callbacks for stages, streamed
  segments and cancelling.
- Tests for the app's saved transcripts.

### Changed
- **Audio decoding:** audio goes to faster-whisper and pyannote as samples in memory.
  Their own decoders (PyAV, torchcodec) broke on current versions.
- **pyannote.audio 4 support:** uses `speaker-diarization-community-1` with the `token`
  argument (3.x keeps `speaker-diarization-3.1`). The token can also come from
  `~/.config/audio-transcriber/hf_token`.
- **Clearer error:** a missing or refused speaker-model download now raises
  `DiarizationAccessError` with a plain explanation.
- **requirements.txt** now includes the CPU torch index, full PySide6 (playback needs
  QtMultimedia) and pytest.
- Built and tested on Python 3.14.

## [Unreleased] — v0.0.0 history

### 2026-10-23 — Project kickoff + core implementation

**Planning (M0 groundwork)**
- Added planning docs under `docs/v0.0.0/`: `analysis.md` and `plan.md`.
- Locked the three founding decisions: **both interfaces** (CLI core + GUI on top),
  **speaker labels required** (diarization in scope for v0), **fully offline**.
- Probed the environment: Python 3.12, ffmpeg present, **no GPU → CPU-only baseline**.
  Defaults set accordingly (`medium` model, `int8` compute type).
- **Resolved analysis open-question Q1 (WhisperX vs. hand-rolled):** chose
  **hand-rolled `faster-whisper` + `pyannote`** over WhisperX — fewer fragile pinned
  deps on Python 3.12, and word-level alignment (WhisperX's main extra) is weak for
  Japanese anyway. Speaker assignment is done by segment/word↔turn temporal overlap.

**Core library (`transcriber/`) — milestones M1–M3**
- `model.py`: `Transcript` / `Segment` / `Word` dataclasses; `speakers`/`text`
  properties; JSON-serializable `to_dict()`.
- `config.py`: `Config` with hardware-aware `resolve()` (device auto-detect, compute
  type), supported languages (es/en/ja), model-size list.
- `audio.py`: ffmpeg ingest → 16 kHz mono WAV; `ensure_ffmpeg()`, `probe_duration()`.
- `backends/base.py` + `backends/faster_whisper_backend.py`: `TranscriptionBackend`
  interface and the offline faster-whisper implementation (lazy ML import, VAD filter,
  word timestamps).
- `diarization.py`: `PyannoteDiarizer` (lazy, HF-token aware), stable `Speaker N`
  relabeling, and the **pure** `assign_speakers()` overlap function.
- `formats.py`: render to `txt` (speaker-grouped), `srt`, `vtt`, `json` (canonical).
- `pipeline.py`: end-to-end `transcribe_file()` orchestration + folder iteration.

**Interfaces — milestones M4–M5**
- `cli/main.py`: stdlib-argparse CLI (`transcribe`), single-file and folder/batch,
  per-file failure tolerance, all output formats. Heavy imports deferred so
  `--help`/`--version` work without the ML stack.
- `gui/app.py`: minimal PySide6 window (choose file → threaded transcribe → view →
  export). Scaffold.

**Project scaffolding (M0)**
- `pyproject.toml` (with `transcribe` entry point, `gui`/`dev` extras),
  `requirements.txt`, `.gitignore`, `README.md` (incl. one-time pyannote/HF setup).
- `tests/`: `test_formats.py` and `test_diarization.py` — pure unit tests, no ML deps.

### 2026-10-23 — License review for public release
- Reviewed all dependency licenses for public-repo safety: faster-whisper/CTranslate2/
  Whisper weights/pyannote.audio all **MIT**, torch **BSD-3**, PySide6 **LGPLv3**.
  None impose terms on our own code (nothing is redistributed — pip installs it).
  Cleared repo of secrets/audio/paths (only an `hf_xxxx` placeholder in README).
- Added `LICENSE` (MIT) to match the `pyproject.toml` declaration.
- Documented third-party licenses + the PySide6 LGPL bundling caveat in the README.

### 2026-10-23 — Landing page + public release
- Added `index.html` — a static landing page matching the instax-printing site
  (same layout/CSS, indigo theme): hero with a diarized multilingual transcript
  mockup, features, how-it-works, languages/models table, install, contribute,
  support (GitHub Sponsors / PayPal / De Una QR), MIT open-source section, footer.
- Added `assets/deuna-qr.png` for the support modal.
- Published the repository publicly as `mnavas/audio-transcriber`.

### Still to do for the v0.0.0 release
- Install the ML stack in a venv and run the first real es/en/ja transcriptions
  (M1–M2 checkpoints) on sample audio.
- Verify a 2-speaker conversation comes out labeled correctly end-to-end.
- Smoke-test the GUI on one file.
- Tag `v0.0.0`.
