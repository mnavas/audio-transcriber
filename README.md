# Audio Transcriber

Offline, multilingual transcription of **conversations** — Spanish, English and
Japanese — with **speaker labels** and timestamps. Everything runs locally; audio
never leaves your machine.

- **ASR:** [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (offline Whisper)
- **Speakers:** [pyannote.audio](https://github.com/pyannote/pyannote-audio) diarization
- **Interfaces:** a desktop app and a CLI (`transcribe`), both over one reusable core
- **Outputs:** `.txt`, `.srt`, `.vtt`, `.json`

See [docs/v0.0.0/](docs/v0.0.0/) for the plan and analysis, and
[changelog.md](changelog.md) for progress.

![Audio Transcriber desktop app](assets/app.jpg)

## Desktop app

Drop recordings in (audio or video, one or many) and they're transcribed one after
another. The transcript appears **line by line as it's recognised**, with progress and
time left.

- **Click any line to hear it**; the line being played is highlighted and followed.
  Space plays/pauses, Ctrl+← / Ctrl+→ skip 5 s, and the speed goes from 0.75× to 2×.
- **Name the speakers:** click a speaker chip (or a name in the transcript) to rename
  "Speaker 1" to "Ana" everywhere, including in exports.
- **Fix words:** double-click a line to correct it (Enter saves, Esc cancels).
- **Search** (Ctrl+F) highlights every match; Enter jumps to the next.
- **Export** (Ctrl+E) to `.txt`, `.srt`, `.vtt` or `.json`, or copy all the text.
- **Language:** detect automatically, or pick Spanish / English / Japanese.
- **Accuracy:** Fast, Balanced or Best (Whisper `small` / `medium` / `large-v3`).
  Each model downloads once, the first time it's used.
- **Speaker labels** (optional): the app walks you through the one-time Hugging Face
  token. If labels fail, the transcript is kept and you can add them later without
  transcribing again.
- Transcripts, speaker names and corrections are kept between runs in
  `~/.local/share/audio-transcriber/`; nothing is written next to your recordings.

## Install as an app

**Windows 10 or 11**

1. [Download the ZIP](https://github.com/mnavas/audio-transcriber/archive/refs/heads/main.zip), right-click it, choose **Extract All**, and put the folder where it can stay.
2. Double-click **install.bat**. If Windows says it protected your PC, click **More info**, then **Run anyway**.
3. Open **Audio Transcriber** from the Start menu.

**Mac**

In Terminal:

```bash
curl -fsSL https://github.com/mnavas/audio-transcriber/archive/main.tar.gz | tar xz && bash audio-transcriber-main/install.command
```

Then press ⌘ Space, type **Audio Transcriber** and press Return.

**Linux**

```bash
git clone https://github.com/mnavas/audio-transcriber.git
cd audio-transcriber
sudo apt install ffmpeg
./install-desktop.sh
```

On Windows and Mac the installer brings its own Python and ffmpeg and keeps everything inside
this folder (`.tools` and `.venv`). To update, do the same steps again. To take the icon away,
run `install.bat --remove` or `bash install.command --remove`; then delete the folder.
It downloads about 1–2 GB, once. On a Mac it needs Apple Silicon (M1 or newer): PyTorch is no
longer made for Intel Macs.

On Linux, `./install-desktop.sh --remove` removes the launcher and keeps your transcripts, and
`run.sh` rebuilds the environment by itself if a system Python upgrade breaks it.

## Prerequisites (by hand only)

- **Python 3.11+**
- **ffmpeg** on your PATH (`sudo apt install ffmpeg` / `brew install ffmpeg`)
- A **Hugging Face token** for the one-time diarization model download (see below)

## Install (by hand)

```bash
./setup-venv.sh                        # .venv with the ML stack, the app and pytest
source .venv/bin/activate
pip install -e .                       # installs the `transcribe` command
```

> **GPU:** this project was bootstrapped on a CPU-only machine. For CUDA, install the
> matching `torch` build from <https://pytorch.org> *before* `requirements.txt`.

### One-time diarization setup (keeps it offline afterwards)

pyannote's diarization model is gated on Hugging Face. Once:

1. Accept the terms for **`pyannote/speaker-diarization-community-1`** on
   huggingface.co while logged in (with pyannote.audio 3.x it's
   `pyannote/speaker-diarization-3.1` instead).
2. Create a **Read** token and either paste it in the app when it asks, or:
   ```bash
   export HF_TOKEN=hf_xxxxxxxxxxxxxxxxx
   # or save it where the app keeps it:
   echo hf_xxx > ~/.config/audio-transcriber/hf_token && chmod 600 ~/.config/audio-transcriber/hf_token
   ```

The weights download on first run and are cached; after that diarization works offline.
(You can skip all of this and run with `--no-diarize` for a plain transcript.)

## Usage (CLI)

```bash
transcribe recording.m4a                      # auto language, speakers, .txt
transcribe ./recordings --format srt          # whole folder -> subtitles
transcribe interview.wav --language ja --num-speakers 2 --model large-v3
transcribe meeting.mp3 --no-diarize --format all --output-dir ./out
```

Key flags: `--language auto|es|en|ja`, `--model {tiny,base,small,medium,large-v3}`,
`--device auto|cpu|cuda`, `--diarize/--no-diarize`, `--num-speakers N`,
`--format {txt,srt,vtt,json,all}`, `--output-dir DIR`.

## Usage (desktop app)

```bash
./run.sh                 # or "Audio Transcriber" in the app grid
./run.sh talk.m4a        # open with files queued
```

## Model-size guidance (CPU)

`large-v3` is most accurate (best for Japanese and noisy audio) but slow on CPU.
Start with `medium`; drop to `small` for speed, raise to `large-v3` for accuracy.

## Development

```bash
pytest        # formats, speaker assignment and the app's saved transcripts
```

## License

This project is licensed under the **MIT License** — see [LICENSE](LICENSE).

It depends on third-party packages that are installed separately (not redistributed
here); each keeps its own license:

- faster-whisper — MIT · CTranslate2 — MIT · Whisper model weights — MIT
- pyannote.audio — MIT (the pretrained diarization models are gated on Hugging Face
  and require accepting their terms once before download)
- PyTorch / torchaudio — BSD-3-Clause
- PySide6 (optional GUI) — LGPLv3. Used here as a standard pip dependency; if you later
  **bundle** the app (e.g. PyInstaller), follow the LGPL relinking/notice terms. The GUI
  uses only QtWidgets/QtCore — avoid the GPL-licensed QtCharts/QtDataVisualization.

