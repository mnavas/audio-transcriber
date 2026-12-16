"""Audio Transcriber — desktop app.

Drop recordings in, watch the transcript appear line by line, click any line to
hear it, name the speakers, fix words, export. Everything runs on this computer.

Run with ``python -m gui.app`` (or ``./run.sh``).
"""

from __future__ import annotations

import bisect
import os
import sys
import time
from dataclasses import replace
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, QRectF, QSettings, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import (QAction, QColor, QDesktopServices, QFont, QGuiApplication, QIcon,
                           QKeySequence, QPainter, QPen, QShortcut)
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
                               QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMainWindow, QMenu, QMessageBox, QPlainTextEdit,
                               QProgressBar, QPushButton, QScrollArea, QSizePolicy, QSlider,
                               QSplitter, QStackedWidget, QVBoxLayout, QWidget)

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from gui.store import Entry, Store  # noqa: E402
from transcriber import formats  # noqa: E402
from transcriber.audio import AUDIO_EXTENSIONS  # noqa: E402
from transcriber.config import SUPPORTED_LANGUAGES, Config  # noqa: E402

APP_ID = "io.github.mnavas.AudioTranscriber"
APP_NAME = "Audio Transcriber"

ACCENT = "#6366F1"
ACCENT_DIM = "#4F46E5"
BG = "#121218"
PANEL = "#1A1A23"
CARD = "#22222D"
LINE = "#2E2E3B"
TEXT = "#E8E8F0"
MUTED = "#9090A4"
DANGER = "#F05A6B"

# Speaker colours, in order of first appearance.
SPEAKER_COLOURS = ["#60A5FA", "#F59E0B", "#34D399", "#F472B6", "#A78BFA", "#F87171",
                   "#2DD4BF", "#FACC15"]

# Accuracy presets shown to the user → Whisper model sizes.
ACCURACY = [
    ("Fast", "small", "Quick drafts. Fine for clear speech."),
    ("Balanced", "medium", "Good accuracy at a reasonable speed (recommended)."),
    ("Best", "large-v3", "Most accurate, best for Japanese and noisy audio. Slow on CPU."),
]
MODEL_DOWNLOAD = {"small": "about 500 MB", "medium": "about 1.5 GB", "large-v3": "about 3 GB"}

STAGE_TEXT = {
    "decode": "Reading the audio…",
    "load": "Loading the speech model…",
    "transcribe": "Transcribing…",
    "diarize": "Telling the speakers apart…",
}

DIARIZE_MODEL_URL = "https://huggingface.co/pyannote/speaker-diarization-community-1"
TOKEN_URL = "https://huggingface.co/settings/tokens"

STYLE = f"""
* {{ font-size: 10.5pt; }}
QMainWindow, QWidget#root {{ background: {BG}; color: {TEXT}; }}
QWidget {{ color: {TEXT}; }}
QLabel {{ background: transparent; }}
QLabel#muted, QLabel.muted {{ color: {MUTED}; }}
QFrame#topbar {{ background: {PANEL}; border-bottom: 1px solid {LINE}; }}
QFrame#side {{ background: {PANEL}; border-right: 1px solid {LINE}; }}
QFrame#player {{ background: {PANEL}; border-top: 1px solid {LINE}; }}
QPushButton {{ background: {CARD}; border: 1px solid {LINE}; border-radius: 7px;
               padding: 6px 12px; }}
QPushButton:hover {{ border-color: {ACCENT}; }}
QPushButton:disabled {{ color: #5a5a6a; border-color: #26262f; }}
QPushButton#primary {{ background: {ACCENT_DIM}; border: none; color: white; font-weight: 600; }}
QPushButton#primary:hover {{ background: {ACCENT}; }}
QPushButton#danger:hover {{ border-color: {DANGER}; color: {DANGER}; }}
QPushButton#flat {{ background: transparent; border: none; color: {MUTED}; padding: 4px 6px; }}
QPushButton#flat:hover {{ color: {TEXT}; }}
QPushButton#play {{ background: {ACCENT_DIM}; border: none; border-radius: 18px; color: white;
                    font-size: 13pt; min-width: 36px; max-width: 36px; min-height: 36px; max-height: 36px; padding: 0; }}
QPushButton#play:hover {{ background: {ACCENT}; }}
QComboBox {{ background: {CARD}; border: 1px solid {LINE}; border-radius: 7px; padding: 5px 10px; }}
QComboBox:hover {{ border-color: {ACCENT}; }}
QComboBox QAbstractItemView {{ background: {CARD}; border: 1px solid {LINE}; selection-background-color: {ACCENT_DIM}; }}
QLineEdit, QPlainTextEdit {{ background: {CARD}; border: 1px solid {LINE}; border-radius: 7px; padding: 5px 9px;
                             selection-background-color: {ACCENT_DIM}; }}
QLineEdit:focus, QPlainTextEdit:focus {{ border-color: {ACCENT}; }}
QCheckBox {{ spacing: 7px; }}
QCheckBox::indicator {{ width: 30px; height: 16px; border-radius: 8px; background: #3a3a48; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; }}
QListWidget#queue {{ background: transparent; border: none; outline: none; }}
QListWidget#queue::item {{ border-radius: 9px; margin: 2px 6px; }}
QListWidget#queue::item:selected {{ background: {CARD}; }}
QListWidget#queue::item:hover:!selected {{ background: #1f1f29; }}
QProgressBar {{ background: #2a2a36; border: none; border-radius: 2px; max-height: 4px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 2px; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget#lines {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: #3a3a4a; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QSlider::groove:horizontal {{ height: 4px; background: #33333f; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: white; width: 12px; height: 12px; margin: -4px 0; border-radius: 6px; }}
QMenu {{ background: {CARD}; border: 1px solid {LINE}; padding: 4px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 5px; }}
QMenu::item:selected {{ background: {ACCENT_DIM}; }}
QToolTip {{ background: {CARD}; color: {TEXT}; border: 1px solid {LINE}; padding: 5px; }}
QDialog {{ background: {PANEL}; }}
"""


def clock(seconds: Optional[float]) -> str:
    if seconds is None:
        return "–:––"
    s = int(max(0, seconds))
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def friendly_duration(seconds: float) -> str:
    seconds = int(seconds)
    if seconds < 60:
        return "under a minute"
    m = round(seconds / 60)
    if m < 60:
        return f"about {m} min"
    return f"about {m // 60} h {m % 60:02d} min"


def model_cached(size: str) -> bool:
    hub = Path(os.environ.get("HF_HOME", os.path.expanduser("~/.cache/huggingface"))) / "hub"
    return (hub / f"models--Systran--faster-whisper-{size}").exists()


def has_audio_suffix(p: Path) -> bool:
    return p.suffix.lower() in AUDIO_EXTENSIONS


# ─────────────────────────────── background work ───────────────────────────────

class Worker(QObject):
    """Runs one recording through the pipeline on a background thread."""

    stage = Signal(str)
    segment = Signal(object, float)
    done = Signal(object, str)      # transcript, note (e.g. speaker-label failure)
    failed = Signal(str)
    stopped = Signal()

    def __init__(self, path: str, config: Config, diarize: bool, speakers_only=None):
        super().__init__()
        self.path, self.config, self.diarize = path, config, diarize
        self.speakers_only = speakers_only   # existing Transcript: only add speaker labels
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        from transcriber import audio
        from transcriber.pipeline import Cancelled, transcribe_file
        try:
            if self.speakers_only is not None:
                transcript = self.speakers_only
            else:
                transcript = transcribe_file(
                    self.path, replace(self.config, diarize=False),
                    on_stage=self.stage.emit,
                    on_segment=lambda s, f: self.segment.emit(s, f),
                    should_stop=lambda: self._stop)
            note = ""
            if self.diarize and not self._stop:
                self.stage.emit("diarize")
                note = self._add_speakers(transcript, audio)
            if self._stop:
                self.stopped.emit()
                return
            self.done.emit(transcript, note)
        except Cancelled:
            self.stopped.emit()
        except Exception as exc:  # noqa: BLE001 - shown to the user
            self.failed.emit(str(exc).strip() or exc.__class__.__name__)

    def _add_speakers(self, transcript, audio) -> str:
        from transcriber.diarization import DiarizationAccessError, PyannoteDiarizer, assign_speakers
        wav = None
        try:
            wav = audio.decode_to_wav(self.path)
            turns = PyannoteDiarizer(self.config).diarize(str(wav))
            assign_speakers(transcript.segments, turns)
            return ""
        except DiarizationAccessError:
            return ("Speaker labels need a one-time setup: a free Hugging Face token, so the "
                    "speaker model can download.")
        except Exception as exc:  # noqa: BLE001 - keep the transcript, explain why
            return f"Speaker labels couldn't be added: {str(exc).splitlines()[0][:300]}"
        finally:
            if wav is not None:
                try:
                    Path(wav).unlink(missing_ok=True)
                except OSError:
                    pass


# ─────────────────────────────── small widgets ───────────────────────────────

class DropZone(QFrame):
    """The big empty-state target, also clickable."""

    clicked = Signal()

    def __init__(self):
        super().__init__()
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumSize(420, 260)
        self.hover = False

    def mousePressEvent(self, e):
        self.clicked.emit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect().adjusted(30, 30, -30, -30)
        p.setPen(QPen(QColor(ACCENT if self.hover else "#3b3b4c"), 2, Qt.PenStyle.DashLine))
        p.setBrush(QColor("#1b1b26" if self.hover else "#16161e"))
        p.drawRoundedRect(r, 18, 18)
        # microphone glyph
        cx, cy = r.center().x(), r.center().y() - 46
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(ACCENT))
        p.drawRoundedRect(QRectF(cx - 14, cy - 30, 28, 46), 14, 14)
        pen = QPen(QColor(ACCENT), 4); pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(cx - 24, cy - 10, 48, 40, 200 * 16, 140 * 16)
        p.drawLine(cx, cy + 30, cx, cy + 40)
        p.setPen(QColor(TEXT))
        f = QFont(self.font()); f.setPointSizeF(15); f.setWeight(QFont.Weight.DemiBold); p.setFont(f)
        p.drawText(r.adjusted(0, 50, 0, 0), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
                   "Drop recordings here")
        f.setPointSizeF(10.5); f.setWeight(QFont.Weight.Normal); p.setFont(f)
        p.setPen(QColor(MUTED))
        p.drawText(r.adjusted(0, 150, 0, 0), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
                   "or click to choose files · audio or video · Spanish, English, Japanese\n"
                   "Everything stays on this computer.")


class QueueRow(QWidget):
    """One recording in the side list: name, status line and a thin progress bar."""

    def __init__(self, entry: Entry):
        super().__init__()
        self.entry = entry
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 9, 12, 9)
        lay.setSpacing(3)
        top = QHBoxLayout(); top.setSpacing(8)
        self.dot = QLabel("●"); self.dot.setFixedWidth(12)
        self.title = QLabel(entry.name)
        self.title.setStyleSheet("font-weight: 600;")
        self.title.setMinimumWidth(10)
        top.addWidget(self.dot); top.addWidget(self.title, 1)
        lay.addLayout(top)
        self.status = QLabel(); self.status.setObjectName("muted")
        self.status.setStyleSheet(f"color: {MUTED}; font-size: 9.5pt;")
        self.status.setContentsMargins(20, 0, 0, 0)
        lay.addWidget(self.status)
        self.bar = QProgressBar(); self.bar.setTextVisible(False); self.bar.setRange(0, 1000)
        self.bar.setFixedHeight(4)
        lay.addWidget(self.bar)
        self.refresh()

    def refresh(self, stage: str = "", fraction: float = 0.0, eta: str = ""):
        e = self.entry
        colour, text = MUTED, ""
        self.bar.setVisible(e.status == "running")
        if e.status == "queued":
            colour, text = "#5b5b70", "Waiting"
        elif e.status == "running":
            colour = ACCENT
            if stage == "transcribe" and fraction > 0:
                text = f"Transcribing · {int(fraction * 100)}%" + (f" · {eta.replace('about ', '~')} left" if eta else "")
                self.bar.setRange(0, 1000); self.bar.setValue(int(fraction * 1000))
            else:
                text = STAGE_TEXT.get(stage, "Starting…")
                self.bar.setRange(0, 0)   # busy
        elif e.status == "done":
            colour = "#34D399"
            t = e.transcript
            bits = [clock(t.duration)] if t and t.duration else []
            if t and t.language:
                bits.append(SUPPORTED_LANGUAGES.get(t.language, t.language))
            if t and t.speakers:
                n = len(t.speakers); bits.append(f"{n} speaker{'s' if n != 1 else ''}")
            if e.note:
                bits.append("no speaker labels")
            text = " · ".join(bits) or "Done"
        elif e.status == "failed":
            colour, text = DANGER, "Failed — " + (e.error.splitlines()[0] if e.error else "")
        elif e.status == "stopped":
            colour, text = "#F59E0B", "Stopped · right-click to try again"
        self.dot.setStyleSheet(f"color: {colour}; font-size: 9pt;")
        self.status.setText(text)
        self.status.setToolTip(e.error or e.note or e.path)
        self.title.setToolTip(e.path)


class SpeakerChip(QPushButton):
    def __init__(self, label: str, name: str, colour: str):
        super().__init__(f"●  {name}")
        self.label = label
        c = QColor(colour)
        rgb = f"{c.red()}, {c.green()}, {c.blue()}"
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Click to rename this speaker everywhere")
        self.setStyleSheet(
            f"QPushButton {{ background: rgba({rgb}, 0.13); color: {colour}; border: 1px solid rgba({rgb}, 0.35);"
            f" border-radius: 12px; padding: 3px 12px; font-weight: 600; }}"
            f"QPushButton:hover {{ border-color: {colour}; }}")


class LineRow(QFrame):
    """One transcript line: time, optional speaker heading, and the text."""

    seek = Signal(int)          # segment index
    edited = Signal(int, str)
    rename = Signal(str)        # speaker label

    def __init__(self, index: int, start: float, text: str, speaker_label: Optional[str],
                 speaker_name: str, colour: str, show_speaker: bool, edited: bool):
        super().__init__()
        self.index, self._text, self.speaker_label = index, text, speaker_label
        self.setObjectName("line")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.colour = colour
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 8 if show_speaker else 3, 14, 3)
        lay.setSpacing(14)
        self.time = QLabel(clock(start))
        self.time.setFixedWidth(52)
        self.time.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        self.time.setStyleSheet(f"color: {MUTED}; font-family: monospace; font-size: 9.5pt; padding-top: 2px;")
        lay.addWidget(self.time, 0, Qt.AlignmentFlag.AlignTop)
        col = QVBoxLayout(); col.setSpacing(2)
        if show_speaker and speaker_label:
            who = QPushButton(speaker_name)
            who.setObjectName("flat")
            who.setCursor(Qt.CursorShape.PointingHandCursor)
            who.setToolTip("Rename this speaker")
            who.setStyleSheet(f"QPushButton {{ color: {colour}; font-weight: 700; text-align: left;"
                              f" background: transparent; border: none; padding: 0; }}"
                              f"QPushButton:hover {{ text-decoration: underline; }}")
            who.clicked.connect(lambda: self.rename.emit(self.speaker_label))
            col.addWidget(who, 0, Qt.AlignmentFlag.AlignLeft)
        self.label = QLabel()
        self.label.setWordWrap(True)
        self.label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.label.setStyleSheet("font-size: 11pt; line-height: 140%;")
        self.label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        col.addWidget(self.label)
        self.editor: Optional[QPlainTextEdit] = None
        self.col = col
        lay.addLayout(col, 1)
        self.mark = QLabel("✎" if edited else "")
        self.mark.setToolTip("You corrected this line")
        self.mark.setStyleSheet(f"color: {MUTED};")
        self.mark.setFixedWidth(14)
        lay.addWidget(self.mark, 0, Qt.AlignmentFlag.AlignTop)
        self.current = False
        self.match = ""
        self._render()

    def _render(self):
        from html import escape
        t = escape(self._text)
        if self.match:
            import re
            t = re.sub(re.escape(escape(self.match)),
                       lambda m: f"<span style='background-color:#4F46E5; color:#ffffff'>{m.group(0)}</span>",
                       t, flags=re.IGNORECASE)
        self.label.setText(t)
        self.setStyleSheet(
            f"QFrame#line {{ background: {'#23233a' if self.current else 'transparent'};"
            f" border-left: 3px solid {self.colour if self.current else 'transparent'}; border-radius: 4px; }}"
            f"QFrame#line:hover {{ background: {'#23233a' if self.current else '#1c1c26'}; }}")

    def set_current(self, on: bool):
        if on != self.current:
            self.current = on
            self._render()

    def set_match(self, needle: str):
        if needle != self.match:
            self.match = needle
            self._render()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.editor is None:
            self.seek.emit(self.index)

    def mouseDoubleClickEvent(self, e):
        self.start_edit()

    def start_edit(self):
        if self.editor is not None:
            return
        ed = QPlainTextEdit(self._text)
        ed.setFixedHeight(max(60, self.label.height() + 26))
        ed.installEventFilter(self)
        self.label.hide()
        self.col.addWidget(ed)
        self.editor = ed
        ed.setFocus()
        ed.selectAll()

    def finish_edit(self, keep: bool):
        if self.editor is None:
            return
        new = self.editor.toPlainText().strip()
        ed, self.editor = self.editor, None
        ed.removeEventFilter(self)
        ed.hide(); self.col.removeWidget(ed); ed.setParent(None); ed.deleteLater()
        self.label.show()
        if keep and new and new != self._text:
            self._text = new
            self.mark.setText("✎")
            self._render()
            self.edited.emit(self.index, new)

    def eventFilter(self, obj, ev):
        from PySide6.QtCore import QEvent
        if obj is self.editor:
            if ev.type() == QEvent.Type.KeyPress:
                if ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not ev.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                    self.finish_edit(True); return True
                if ev.key() == Qt.Key.Key_Escape:
                    self.finish_edit(False); return True
            elif ev.type() == QEvent.Type.FocusOut:
                QTimer.singleShot(0, lambda: self.finish_edit(True))
        return False


class TokenDialog(QDialog):
    """One-time setup for speaker labels (the speaker model is gated on Hugging Face)."""

    def __init__(self, parent=None, reason: str = ""):
        super().__init__(parent)
        self.setWindowTitle("Set up speaker labels")
        self.setMinimumWidth(520)
        lay = QVBoxLayout(self); lay.setSpacing(12); lay.setContentsMargins(22, 20, 22, 18)
        h = QLabel("Speaker labels need a one-time download")
        h.setStyleSheet("font-size: 13pt; font-weight: 700;")
        lay.addWidget(h)
        if reason:
            r = QLabel(reason); r.setWordWrap(True)
            r.setStyleSheet(f"color: {DANGER};")
            lay.addWidget(r)
        body = QLabel(
            "The model that tells voices apart is free but needs a Hugging Face account to "
            "download, once. After that it works offline and your audio never leaves this computer."
            f"<ol style='margin-left:-20px'>"
            f"<li>Accept the model's terms: <a href='{DIARIZE_MODEL_URL}' style='color:{ACCENT}'>"
            f"pyannote/speaker-diarization-community-1</a></li>"
            f"<li>Create a <b>Read</b> token: <a href='{TOKEN_URL}' style='color:{ACCENT}'>huggingface.co/settings/tokens</a></li>"
            "<li>Paste it here.</li></ol>")
        body.setWordWrap(True); body.setOpenExternalLinks(True)
        body.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(body)
        self.token = QLineEdit()
        self.token.setPlaceholderText("hf_…")
        self.token.setEchoMode(QLineEdit.EchoMode.Password)
        lay.addWidget(self.token)
        note = QLabel("Saved only on this computer (~/.config/audio-transcriber/hf_token).")
        note.setStyleSheet(f"color: {MUTED}; font-size: 9.5pt;")
        lay.addWidget(note)
        bb = QDialogButtonBox()
        self.ok = bb.addButton("Save token", QDialogButtonBox.ButtonRole.AcceptRole)
        self.ok.setObjectName("primary")
        bb.addButton("Not now", QDialogButtonBox.ButtonRole.RejectRole)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        self.ok.setEnabled(False)
        self.token.textChanged.connect(lambda t: self.ok.setEnabled(len(t.strip()) > 8))
        lay.addWidget(bb)


# ─────────────────────────────── main window ───────────────────────────────

class MainWindow(QMainWindow):
    def __init__(self, store: Optional[Store] = None, settings: Optional[QSettings] = None):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1240, 800)
        self.setAcceptDrops(True)
        self.store = store or Store()
        self.settings = settings or QSettings("mnavas", "AudioTranscriber")
        self.entries: list[Entry] = self.store.load()
        self.current: Optional[Entry] = None      # shown on the right
        self.running: Optional[Entry] = None      # being transcribed
        self.thread: Optional[QThread] = None
        self.worker: Optional[Worker] = None
        self.stage = ""
        self.fraction = 0.0
        self.started_at = 0.0
        self.rows: list[LineRow] = []
        self.starts: list[float] = []
        self.matches: list[int] = []
        self.match_pos = -1
        self.player = None
        self._build()
        self._load_options()
        for e in self.entries:
            self._add_row(e)
        if self.entries:
            self.queue.setCurrentRow(0)
        self._update_empty()

    # ── layout ──
    def _build(self):
        root = QWidget(); root.setObjectName("root")
        self.setCentralWidget(root)
        v = QVBoxLayout(root); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0)

        # top bar: what to do + how
        top = QFrame(); top.setObjectName("topbar")
        t = QHBoxLayout(top); t.setContentsMargins(16, 10, 16, 10); t.setSpacing(10)
        logo = QLabel("🎙  Audio Transcriber"); logo.setStyleSheet("font-size: 12.5pt; font-weight: 700;")
        t.addWidget(logo)
        t.addSpacing(14)
        self.add_btn = QPushButton("＋  Add recordings"); self.add_btn.setObjectName("primary")
        self.add_btn.setToolTip("Add audio or video files (Ctrl+O)")
        self.add_btn.clicked.connect(self.choose_files)
        t.addWidget(self.add_btn)
        t.addStretch(1)

        def caption(text):
            c = QLabel(text); c.setStyleSheet(f"color: {MUTED};"); return c
        t.addWidget(caption("Language"))
        self.lang = QComboBox()
        self.lang.addItem("Detect automatically", None)
        for code, name in SUPPORTED_LANGUAGES.items():
            self.lang.addItem(name, code)
        self.lang.setToolTip("Pick the language if you know it; detection works best on clear speech")
        t.addWidget(self.lang)
        t.addSpacing(6)
        t.addWidget(caption("Accuracy"))
        self.acc = QComboBox()
        for label, model, tip in ACCURACY:
            self.acc.addItem(label, model)
            self.acc.setItemData(self.acc.count() - 1, tip, Qt.ItemDataRole.ToolTipRole)
        self.acc.setToolTip("Higher accuracy is slower. The model downloads once, the first time.")
        t.addWidget(self.acc)
        t.addSpacing(6)
        self.spk = QCheckBox("Speaker labels")
        self.spk.setToolTip("Tell the voices apart (Speaker 1, Speaker 2…)")
        self.spk.toggled.connect(self._speakers_toggled)
        t.addWidget(self.spk)
        self.spk_n = QComboBox()
        self.spk_n.addItem("Any number", 0)
        for n in range(2, 9):
            self.spk_n.addItem(f"{n} people", n)
        self.spk_n.setToolTip("If you know how many people talk, telling the app helps")
        t.addWidget(self.spk_n)
        for w in (self.lang, self.acc, self.spk_n):
            w.currentIndexChanged.connect(self._save_options)
        v.addWidget(top)

        split = QSplitter(); split.setHandleWidth(1)
        split.setStyleSheet(f"QSplitter::handle {{ background: {LINE}; }}")
        v.addWidget(split, 1)

        # left: recordings
        side = QFrame(); side.setObjectName("side")
        s = QVBoxLayout(side); s.setContentsMargins(0, 12, 0, 8); s.setSpacing(6)
        head = QLabel("RECORDINGS"); head.setStyleSheet(f"color: {MUTED}; font-size: 9pt; font-weight: 700; letter-spacing: 1px;")
        head.setContentsMargins(18, 0, 0, 0)
        s.addWidget(head)
        self.queue = QListWidget(); self.queue.setObjectName("queue")
        self.queue.currentRowChanged.connect(self._select)
        self.queue.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.queue.customContextMenuRequested.connect(self._queue_menu)
        self.queue.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        s.addWidget(self.queue, 1)
        self.side_hint = QLabel("Nothing here yet.\nDrop audio or video files anywhere\nin this window.")
        self.side_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.side_hint.setStyleSheet(f"color: {MUTED};")
        s.addWidget(self.side_hint, 1)
        side.setMinimumWidth(250)
        split.addWidget(side)

        # right: empty state or transcript
        self.stack = QStackedWidget()
        self.drop = DropZone(); self.drop.clicked.connect(self.choose_files)
        self.stack.addWidget(self.drop)
        self.stack.addWidget(self._build_doc())
        split.addWidget(self.stack)
        split.setStretchFactor(1, 1)
        split.setSizes([290, 950])

        # shortcuts
        QShortcut(QKeySequence.StandardKey.Open, self, self.choose_files)
        QShortcut(QKeySequence.StandardKey.Find, self, lambda: (self.search.setFocus(), self.search.selectAll()))
        QShortcut(QKeySequence("Ctrl+E"), self, lambda: self.export_btn.click())
        QShortcut(QKeySequence("Ctrl+Shift+C"), self, self.copy_all)
        sp = QShortcut(QKeySequence(Qt.Key.Key_Space), self, self.toggle_play)
        sp.setContext(Qt.ShortcutContext.WindowShortcut)
        QShortcut(QKeySequence("Ctrl+Left"), self, lambda: self.skip(-5))
        QShortcut(QKeySequence("Ctrl+Right"), self, lambda: self.skip(5))

    def _build_doc(self) -> QWidget:
        doc = QWidget()
        d = QVBoxLayout(doc); d.setContentsMargins(0, 0, 0, 0); d.setSpacing(0)

        hdr = QWidget()
        h = QVBoxLayout(hdr); h.setContentsMargins(28, 18, 28, 8); h.setSpacing(8)
        row = QHBoxLayout(); row.setSpacing(10)
        self.title = QLabel(); self.title.setStyleSheet("font-size: 16pt; font-weight: 700;")
        self.title.setMinimumWidth(50)
        row.addWidget(self.title, 1)
        self.stop_btn = QPushButton("■  Stop"); self.stop_btn.setObjectName("danger")
        self.stop_btn.setToolTip("Stop transcribing this recording")
        self.stop_btn.clicked.connect(self.stop)
        row.addWidget(self.stop_btn)
        self.speakers_btn = QPushButton("Add speaker labels")
        self.speakers_btn.setToolTip("Work out who is talking, without transcribing again")
        self.speakers_btn.clicked.connect(self.add_speakers)
        row.addWidget(self.speakers_btn)
        self.export_btn = QPushButton("Export  ▾"); self.export_btn.setObjectName("primary")
        self.export_btn.setToolTip("Save as text, subtitles or JSON (Ctrl+E)")
        m = QMenu(self)
        m.addAction("Text document (.txt)", lambda: self.export("txt"))
        m.addAction("Subtitles (.srt)", lambda: self.export("srt"))
        m.addAction("Web subtitles (.vtt)", lambda: self.export("vtt"))
        m.addAction("Data with word timings (.json)", lambda: self.export("json"))
        m.addSeparator()
        m.addAction("Copy all text", self.copy_all)
        self.export_btn.setMenu(m)
        row.addWidget(self.export_btn)
        h.addLayout(row)
        self.meta = QLabel(); self.meta.setStyleSheet(f"color: {MUTED};")
        h.addWidget(self.meta)
        self.progress = QProgressBar(); self.progress.setTextVisible(False); self.progress.setFixedHeight(4)
        self.progress.setRange(0, 1000)
        h.addWidget(self.progress)
        self.notice = QLabel(); self.notice.setWordWrap(True); self.notice.setOpenExternalLinks(False)
        self.notice.setStyleSheet("background: #2a2416; color: #F5C46B; border: 1px solid #4a3d1c;"
                                  " border-radius: 7px; padding: 7px 10px;")
        self.notice.linkActivated.connect(self._notice_link)
        h.addWidget(self.notice)
        tools = QHBoxLayout(); tools.setSpacing(8)
        self.chips = QHBoxLayout(); self.chips.setSpacing(6)
        tools.addLayout(self.chips)
        tools.addStretch(1)
        self.search = QLineEdit(); self.search.setPlaceholderText("Search  (Ctrl+F)")
        self.search.setClearButtonEnabled(True); self.search.setFixedWidth(240)
        self.search.textChanged.connect(self._search)
        self.search.returnPressed.connect(lambda: self._next_match(1))
        tools.addWidget(self.search)
        self.match_lbl = QLabel(); self.match_lbl.setStyleSheet(f"color: {MUTED};")
        tools.addWidget(self.match_lbl)
        h.addLayout(tools)
        d.addWidget(hdr)

        self.scroll = QScrollArea(); self.scroll.setWidgetResizable(True)
        self.lines = QWidget(); self.lines.setObjectName("lines")
        self.lines_lay = QVBoxLayout(self.lines)
        self.lines_lay.setContentsMargins(14, 4, 22, 18); self.lines_lay.setSpacing(0)
        self.lines_lay.addStretch(1)
        self.scroll.setWidget(self.lines)
        d.addWidget(self.scroll, 1)
        self.waiting = QLabel(); self.waiting.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.waiting.setStyleSheet(f"color: {MUTED}; font-size: 11pt;")
        d.addWidget(self.waiting, 1)

        player = QFrame(); player.setObjectName("player")
        p = QHBoxLayout(player); p.setContentsMargins(20, 10, 20, 10); p.setSpacing(12)
        self.back_btn = QPushButton("↺ 5"); self.back_btn.setObjectName("flat")
        self.back_btn.setToolTip("Back 5 seconds (Ctrl+←)"); self.back_btn.clicked.connect(lambda: self.skip(-5))
        p.addWidget(self.back_btn)
        self.play_btn = QPushButton("▶"); self.play_btn.setObjectName("play")
        self.play_btn.setToolTip("Play / pause (Space). Click any line to play from there.")
        self.play_btn.clicked.connect(self.toggle_play)
        p.addWidget(self.play_btn)
        self.fwd_btn = QPushButton("5 ↻"); self.fwd_btn.setObjectName("flat")
        self.fwd_btn.setToolTip("Forward 5 seconds (Ctrl+→)"); self.fwd_btn.clicked.connect(lambda: self.skip(5))
        p.addWidget(self.fwd_btn)
        self.pos_lbl = QLabel("0:00"); self.pos_lbl.setStyleSheet("font-family: monospace;")
        p.addWidget(self.pos_lbl)
        self.seek_bar = QSlider(Qt.Orientation.Horizontal); self.seek_bar.setRange(0, 0)
        self.seek_bar.sliderMoved.connect(lambda ms: self.player and self.player.setPosition(ms))
        p.addWidget(self.seek_bar, 1)
        self.dur_lbl = QLabel("0:00"); self.dur_lbl.setStyleSheet(f"font-family: monospace; color: {MUTED};")
        p.addWidget(self.dur_lbl)
        self.rate = QComboBox()
        for r in (0.75, 1.0, 1.25, 1.5, 2.0):
            self.rate.addItem(f"{r:g}×", r)
        self.rate.setCurrentIndex(1)
        self.rate.setToolTip("Playback speed")
        self.rate.currentIndexChanged.connect(lambda: self.player and self.player.setPlaybackRate(self.rate.currentData()))
        p.addWidget(self.rate)
        self.follow = QCheckBox("Follow"); self.follow.setChecked(True)
        self.follow.setToolTip("Keep the line being played in view")
        p.addWidget(self.follow)
        self.player_bar = player
        d.addWidget(player)
        return doc

    # ── options ──
    def _load_options(self):
        s = self.settings
        for w in (self.lang, self.acc, self.spk_n):
            w.blockSignals(True)
        lang = s.value("language", "")
        self.lang.setCurrentIndex(max(0, self.lang.findData(lang or None)))
        self.acc.setCurrentIndex(max(0, self.acc.findData(s.value("model", "medium"))))
        self.spk.blockSignals(True)
        self.spk.setChecked(str(s.value("speakers", "false")).lower() == "true")
        self.spk.blockSignals(False)
        self.spk_n.setCurrentIndex(max(0, self.spk_n.findData(int(s.value("num_speakers", 0)))))
        self.spk_n.setEnabled(self.spk.isChecked())
        for w in (self.lang, self.acc, self.spk_n):
            w.blockSignals(False)

    def _save_options(self):
        s = self.settings
        s.setValue("language", self.lang.currentData() or "")
        s.setValue("model", self.acc.currentData())
        s.setValue("speakers", "true" if self.spk.isChecked() else "false")
        s.setValue("num_speakers", self.spk_n.currentData())

    def _speakers_toggled(self, on: bool):
        self.spk_n.setEnabled(on)
        if on and not self._ensure_token():
            self.spk.blockSignals(True); self.spk.setChecked(False); self.spk.blockSignals(False)
            self.spk_n.setEnabled(False)
        self._save_options()

    def _ensure_token(self, reason: str = "") -> bool:
        from transcriber.diarization import hf_token, save_hf_token
        if hf_token() and not reason:
            return True
        dlg = TokenDialog(self, reason)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            save_hf_token(dlg.token.text())
            return True
        return False

    def _config(self) -> Config:
        n = self.spk_n.currentData() or None
        return Config(model=self.acc.currentData(), language=self.lang.currentData(),
                      diarize=self.spk.isChecked(), num_speakers=n)

    # ── adding files ──
    def choose_files(self):
        exts = " ".join(f"*{e}" for e in sorted(AUDIO_EXTENSIONS))
        exts += " " + exts.upper()
        start = self.settings.value("last_dir", str(Path.home()))
        files, _ = QFileDialog.getOpenFileNames(self, "Add recordings", start,
                                                f"Audio and video ({exts});;All files (*)")
        if files:
            self.settings.setValue("last_dir", str(Path(files[0]).parent))
            self.add_paths([Path(f) for f in files])

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
            self.drop.hover = True; self.drop.update()

    def dragLeaveEvent(self, e):
        self.drop.hover = False; self.drop.update()

    def dropEvent(self, e):
        self.drop.hover = False; self.drop.update()
        self.add_paths([Path(u.toLocalFile()) for u in e.mimeData().urls() if u.isLocalFile()])

    def add_paths(self, paths: list[Path]) -> int:
        found: list[Path] = []
        for p in paths:
            if p.is_dir():
                found += sorted(q for q in p.rglob("*") if q.is_file() and has_audio_suffix(q))
            elif p.is_file() and has_audio_suffix(p):
                found.append(p)
        skipped = len([p for p in paths if p.is_file() and not has_audio_suffix(p)])
        queued = {e.path for e in self.entries if e.status in ("queued", "running")}
        added = 0
        for p in found:
            if str(p) in queued:
                continue
            e = Entry(path=str(p))
            self.entries.append(e)
            self._add_row(e)
            added += 1
        if added:
            self.store.save_order(self.entries)
            self.queue.setCurrentRow(len(self.entries) - added)
            self._update_empty()
            self._pump()
        msg = f"Added {added} recording{'s' if added != 1 else ''}" if added else "No audio or video files there"
        if skipped:
            msg += f" · skipped {skipped} file{'s' if skipped != 1 else ''} that aren't audio or video"
        self.statusBar().showMessage(msg, 5000)
        return added

    def _add_row(self, e: Entry):
        item = QListWidgetItem()
        row = QueueRow(e)
        item.setSizeHint(row.sizeHint())
        self.queue.addItem(item)
        self.queue.setItemWidget(item, row)

    def _row(self, e: Entry) -> Optional[QueueRow]:
        i = self.entries.index(e) if e in self.entries else -1
        return self.queue.itemWidget(self.queue.item(i)) if i >= 0 else None

    def _update_empty(self):
        has = bool(self.entries)
        self.queue.setVisible(has)
        self.side_hint.setVisible(not has)
        if not has:
            self.stack.setCurrentIndex(0)

    # ── running the queue ──
    def _pump(self):
        if self.running is not None:
            return
        nxt = next((e for e in self.entries if e.status == "queued"), None)
        if nxt is None:
            return
        cfg = self._config()
        nxt.options = {"language": cfg.language, "model": cfg.model, "speakers": cfg.diarize,
                       "num_speakers": cfg.num_speakers}
        self._start(nxt, cfg, cfg.diarize)

    def _start(self, e: Entry, cfg: Config, diarize: bool, speakers_only=None):
        e.status, e.error = "running", ""
        if speakers_only is None:
            e.transcript = None
            e.edited = []
        self.running = e
        self.stage, self.fraction, self.started_at = "", 0.0, time.time()
        self._live: list = []
        self.worker = Worker(e.path, cfg, diarize, speakers_only)
        self.thread = QThread(self)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.stage.connect(self._on_stage)
        self.worker.segment.connect(self._on_segment)
        self.worker.done.connect(self._on_done)
        self.worker.failed.connect(self._on_failed)
        self.worker.stopped.connect(self._on_stopped)
        for sig in (self.worker.done, self.worker.failed, self.worker.stopped):
            sig.connect(self.thread.quit)
        self.thread.finished.connect(self._thread_finished)
        self.thread.start()
        self._refresh_row(e)
        if self.current is e:
            self._show(e)

    def _thread_finished(self):
        if self.worker:
            self.worker.deleteLater()
        if self.thread:
            self.thread.deleteLater()
        self.worker = self.thread = None
        self.running = None
        QTimer.singleShot(0, self._pump)

    def _eta(self) -> str:
        if self.stage != "transcribe" or self.fraction < 0.03:
            return ""
        el = time.time() - self.t_transcribe
        return friendly_duration(el / self.fraction * (1 - self.fraction))

    def _on_stage(self, name: str):
        self.stage = name
        if name == "transcribe":
            self.t_transcribe = time.time()
        e = self.running
        if name == "load" and e and not model_cached(e.options.get("model") or "medium"):
            self.stage = "download"
            STAGE_TEXT["download"] = (f"Downloading the speech model — first time only, "
                                      f"{MODEL_DOWNLOAD.get(e.options.get('model'), 'a large file')}…")
        self._refresh_row(e)
        if self.current is e:
            self._show_progress()

    def _on_segment(self, seg, fraction: float):
        e = self.running
        self.fraction = fraction
        self._live.append(seg)
        self._refresh_row(e)
        if self.current is e:
            if not self.rows:
                self.waiting.hide(); self.scroll.show()
            self._append_line(len(self._live) - 1, seg, e)
            self._show_progress()
            bar = self.scroll.verticalScrollBar()
            if bar.value() >= bar.maximum() - 60:
                QTimer.singleShot(0, lambda: bar.setValue(bar.maximum()))

    def _on_done(self, transcript, note: str):
        e = self.running
        e.transcript, e.note, e.status = transcript, note, "done"
        self.store.save(e)
        self._refresh_row(e)
        if self.current is e:
            self._show(e)
        n = sum(1 for x in self.entries if x.status == "queued")
        self.statusBar().showMessage(f"Finished {e.name}" + (f" · {n} more waiting" if n else ""), 6000)

    def _on_failed(self, msg: str):
        e = self.running
        e.status, e.error = "failed", msg
        self.store.save(e)
        self._refresh_row(e)
        if self.current is e:
            self._show(e)

    def _on_stopped(self):
        e = self.running
        if e.transcript is not None:          # was only adding speaker labels
            e.status = "done"
        else:
            e.status = "stopped"
        self.store.save(e)
        self._refresh_row(e)
        if self.current is e:
            self._show(e)

    def stop(self):
        if self.worker:
            self.worker.stop()
            self.stop_btn.setEnabled(False)
            self.stop_btn.setText("Stopping…")

    def _refresh_row(self, e: Optional[Entry]):
        r = self._row(e) if e else None
        if r:
            r.refresh(self.stage if e is self.running else "", self.fraction, self._eta() if e is self.running else "")

    # ── right side ──
    def _select(self, i: int):
        if 0 <= i < len(self.entries):
            self._show(self.entries[i])

    def _show(self, e: Entry):
        same = self.current is e
        self.current = e
        self.stack.setCurrentIndex(1)
        self.title.setText(e.name)
        self.title.setToolTip(e.path)
        self._clear_lines()
        if not same:
            self._load_media(e)
        segs = e.transcript.segments if e.transcript else (self._live if e is self.running else [])
        for i, s in enumerate(segs):
            self._append_line(i, s, e)
        self._show_progress()
        self._rebuild_chips()
        if self.search.text():
            self._search(self.search.text())

    def _show_progress(self):
        e = self.current
        if e is None:
            return
        running = e is self.running
        self.stop_btn.setVisible(running and e.transcript is None or (running and self.stage == "diarize"))
        self.stop_btn.setEnabled(True); self.stop_btn.setText("■  Stop")
        done = e.status == "done" and e.transcript is not None
        self.export_btn.setEnabled(done)
        self.speakers_btn.setVisible(done and not e.transcript.speakers and self.running is None)
        self.progress.setVisible(running)
        if running:
            if self.stage == "transcribe" and self.fraction > 0:
                self.progress.setRange(0, 1000); self.progress.setValue(int(self.fraction * 1000))
            else:
                self.progress.setRange(0, 0)
        # meta line
        bits = []
        t = e.transcript
        if running:
            txt = STAGE_TEXT.get(self.stage, "Starting…")
            if self.stage == "transcribe" and self.fraction > 0:
                txt = f"Transcribing · {int(self.fraction * 100)}%"
                eta = self._eta()
                if eta:
                    txt += f" · {eta} left"
            bits.append(txt)
        elif t:
            if t.duration:
                bits.append(clock(t.duration))
            if t.language:
                bits.append(SUPPORTED_LANGUAGES.get(t.language, t.language))
            label = next((a for a, m, _ in ACCURACY if m == (e.options.get("model") or t.model)), None)
            if label:
                bits.append(f"{label} accuracy")
            if t.speakers:
                bits.append(f"{len(t.speakers)} speaker{'s' if len(t.speakers) != 1 else ''}")
            bits.append(f"{len(t.segments)} lines")
            if e.edited:
                bits.append(f"{len(e.edited)} corrected")
        self.meta.setText("  ·  ".join(bits))
        # notice
        note = ""
        if e.status == "failed":
            note = f"<b>Couldn't transcribe this file.</b> {e.error}<br><a href='retry' style='color:#F5C46B'>Try again</a>"
        elif e.status == "stopped":
            note = "Stopped before it finished. <a href='retry' style='color:#F5C46B'>Start again</a>"
        elif e.status == "queued":
            ahead = [x for x in self.entries if x.status in ("queued", "running")]
            pos = ahead.index(e) if e in ahead else 0
            note = f"Waiting — {pos} recording{'s' if pos != 1 else ''} ahead of it." if pos else "Starting soon…"
        elif e.note and not running:
            note = (f"{e.note}<br><a href='token' style='color:#F5C46B'>Set up speaker labels</a> · "
                    f"<a href='speakers' style='color:#F5C46B'>Try again</a>")
        elif running and self.stage == "download":
            note = "The speech model downloads once (it's large). After that, everything runs offline."
        self.notice.setText(note)
        self.notice.setVisible(bool(note))
        if note and e.status in ("failed", "stopped"):
            self.notice.setStyleSheet("background: #2d1a1f; color: #F7A1AC; border: 1px solid #5a2a33;"
                                      " border-radius: 7px; padding: 7px 10px;")
        else:
            self.notice.setStyleSheet("background: #2a2416; color: #F5C46B; border: 1px solid #4a3d1c;"
                                      " border-radius: 7px; padding: 7px 10px;")
        # empty transcript area
        empty = not self.rows
        self.scroll.setVisible(not empty)
        self.waiting.setVisible(empty)
        if empty:
            if running:
                self.waiting.setText("The transcript appears here line by line as it's recognised.")
            elif e.status == "done":
                self.waiting.setText("No speech was found in this recording.")
            else:
                self.waiting.setText("")
        self.player_bar.setVisible(Path(e.path).exists() and self.player is not None)

    def _notice_link(self, link: str):
        e = self.current
        if not e:
            return
        if link == "retry":
            self.retry(e)
        elif link == "token":
            if self._ensure_token(reason=e.note):
                self.add_speakers()
        elif link == "speakers":
            self.add_speakers()

    def _colour(self, e: Entry, label: Optional[str]) -> str:
        if not label or not e.transcript:
            return ACCENT
        spk = e.transcript.speakers
        i = spk.index(label) if label in spk else 0
        return SPEAKER_COLOURS[i % len(SPEAKER_COLOURS)]

    def _clear_lines(self):
        for r in self.rows:
            r.hide()
            self.lines_lay.removeWidget(r)
            r.setParent(None)
            r.deleteLater()
        self.rows, self.starts, self.matches, self.match_pos = [], [], [], -1
        self.match_lbl.setText("")

    def _append_line(self, i: int, seg, e: Entry):
        prev = self.rows[-1].speaker_label if self.rows else object()
        show = seg.speaker is not None and seg.speaker != prev
        row = LineRow(i, seg.start, seg.text.strip(), seg.speaker, e.display_speaker(seg.speaker),
                      self._colour(e, seg.speaker), show or (i == 0 and bool(seg.speaker)), i in e.edited)
        row.seek.connect(self._seek_line)
        row.edited.connect(self._line_edited)
        row.rename.connect(self.rename_speaker)
        self.lines_lay.insertWidget(self.lines_lay.count() - 1, row)
        self.rows.append(row)
        self.starts.append(seg.start)

    def _rebuild_chips(self):
        while self.chips.count():
            w = self.chips.takeAt(0).widget()
            if w:
                w.deleteLater()
        e = self.current
        if not e or not e.transcript:
            return
        for label in e.transcript.speakers:
            chip = SpeakerChip(label, e.display_speaker(label), self._colour(e, label))
            chip.clicked.connect(lambda _=False, lb=label: self.rename_speaker(lb))
            self.chips.addWidget(chip)

    def _line_edited(self, i: int, text: str):
        e = self.current
        if not e or not e.transcript:
            return
        seg = e.transcript.segments[i]
        seg.text = text
        seg.words = []          # word timings no longer match the corrected text
        if i not in e.edited:
            e.edited.append(i)
        self.store.save(e)
        self._show_progress()
        self.statusBar().showMessage("Saved your correction", 3000)

    def rename_speaker(self, label: str):
        e = self.current
        if not e or not e.transcript:
            return
        from PySide6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "Rename speaker", f"Name for {label}:",
                                        text=e.display_speaker(label))
        if ok:
            name = name.strip()
            if name and name != label:
                e.names[label] = name
            else:
                e.names.pop(label, None)
            self.store.save(e)
            pos = self.scroll.verticalScrollBar().value()
            self._show(e)
            QTimer.singleShot(0, lambda: self.scroll.verticalScrollBar().setValue(pos))

    # ── search ──
    def _search(self, text: str):
        needle = text.strip()
        self.matches = []
        for r in self.rows:
            hit = bool(needle) and needle.lower() in r._text.lower()
            r.set_match(needle if hit else "")
            if hit:
                self.matches.append(r.index)
        self.match_pos = -1
        if needle:
            self.match_lbl.setText(f"{len(self.matches)} found" if self.matches else "no matches")
            if self.matches:
                self._next_match(1)
        else:
            self.match_lbl.setText("")

    def _next_match(self, step: int):
        if not self.matches:
            return
        self.match_pos = (self.match_pos + step) % len(self.matches)
        self.match_lbl.setText(f"{self.match_pos + 1} of {len(self.matches)}")
        self.scroll.ensureWidgetVisible(self.rows[self.matches[self.match_pos]], 0, 120)

    # ── playback ──
    def _load_media(self, e: Entry):
        try:
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        except ImportError:
            self.player = None
            return
        if self.player is None:
            self.player = QMediaPlayer(self)
            self.audio_out = QAudioOutput(self)
            self.player.setAudioOutput(self.audio_out)
            self.player.positionChanged.connect(self._on_position)
            self.player.durationChanged.connect(lambda ms: (self.seek_bar.setRange(0, ms), self.dur_lbl.setText(clock(ms / 1000))))
            self.player.playbackStateChanged.connect(self._on_play_state)
        self.player.stop()
        if Path(e.path).exists():
            self.player.setSource(QUrl.fromLocalFile(e.path))
            self.player.setPlaybackRate(self.rate.currentData())
        else:
            self.player.setSource(QUrl())
        self.pos_lbl.setText("0:00")

    def toggle_play(self):
        if isinstance(QApplication.focusWidget(), (QLineEdit, QPlainTextEdit)):
            return
        if not self.player or self.player.source().isEmpty():
            return
        from PySide6.QtMultimedia import QMediaPlayer
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def skip(self, seconds: int):
        if self.player:
            self.player.setPosition(max(0, self.player.position() + seconds * 1000))

    def _seek_line(self, i: int):
        if not self.player or self.player.source().isEmpty() or i >= len(self.starts):
            return
        self.player.setPosition(int(self.starts[i] * 1000))
        self.player.play()

    def _on_play_state(self, state):
        from PySide6.QtMultimedia import QMediaPlayer
        self.play_btn.setText("❚❚" if state == QMediaPlayer.PlaybackState.PlayingState else "▶")

    def _on_position(self, ms: int):
        if not self.seek_bar.isSliderDown():
            self.seek_bar.setValue(ms)
        self.pos_lbl.setText(clock(ms / 1000))
        if not self.starts:
            return
        i = bisect.bisect_right(self.starts, ms / 1000) - 1
        for j, r in enumerate(self.rows):
            r.set_current(j == i)
        from PySide6.QtMultimedia import QMediaPlayer
        if (i >= 0 and self.follow.isChecked() and self.player
                and self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState):
            self.scroll.ensureWidgetVisible(self.rows[i], 0, 160)

    # ── actions ──
    def export(self, fmt: str):
        e = self.current
        if not e or not e.transcript:
            return
        src = Path(e.path)
        start = Path(self.settings.value("export_dir", str(src.parent))) / f"{src.stem}.{fmt}"
        path, _ = QFileDialog.getSaveFileName(self, "Export transcript", str(start), f"*.{fmt}")
        if not path:
            return
        if not path.lower().endswith(f".{fmt}"):
            path += f".{fmt}"
        Path(path).write_text(formats.render(e.named_transcript(), fmt), encoding="utf-8")
        self.settings.setValue("export_dir", str(Path(path).parent))
        self.statusBar().showMessage(f"Saved {Path(path).name}", 6000)

    def copy_all(self):
        e = self.current
        if e and e.transcript:
            QGuiApplication.clipboard().setText(formats.render(e.named_transcript(), "txt"))
            self.statusBar().showMessage("Copied the whole transcript", 4000)

    def add_speakers(self):
        e = self.current
        if not e or not e.transcript or self.running is not None:
            if self.running is not None:
                self.statusBar().showMessage("Wait for the current recording to finish first", 4000)
            return
        if not self._ensure_token():
            return
        cfg = self._config()
        cfg.diarize = True
        e.note = ""
        self._start(e, cfg, True, speakers_only=e.transcript)

    def retry(self, e: Entry):
        if e is self.running:
            return
        e.status, e.error, e.note = "queued", "", ""
        e.transcript = None
        self.store.save(e)
        self._refresh_row(e)
        if self.current is e:
            self._show(e)
        self._pump()

    def remove(self, e: Entry):
        if e is self.running:
            self.stop()
            return
        i = self.entries.index(e)
        self.entries.pop(i)
        self.queue.takeItem(i)
        self.store.delete(e)
        self.store.save_order(self.entries)
        if self.current is e:
            self.current = None
            if self.player:
                self.player.stop(); self.player.setSource(QUrl())
            if self.entries:
                self.queue.setCurrentRow(min(i, len(self.entries) - 1))
        self._update_empty()

    def _queue_menu(self, pos):
        item = self.queue.itemAt(pos)
        if not item:
            return
        e = self.entries[self.queue.row(item)]
        m = QMenu(self)
        if e is self.running:
            m.addAction("Stop", self.stop)
        else:
            if e.status in ("failed", "stopped", "done"):
                m.addAction("Transcribe again" if e.status == "done" else "Try again", lambda: self.retry(e))
            m.addAction("Remove from list", lambda: self.remove(e))
        m.addSeparator()
        m.addAction("Show the file", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(e.path).parent))))
        m.exec(self.queue.viewport().mapToGlobal(pos))

    def closeEvent(self, ev):
        if self.running is not None:
            ans = QMessageBox.question(
                self, "Stop transcribing?",
                f"{self.running.name} is still being transcribed. Quit and stop it?\n"
                "You can start it again next time.")
            if ans != QMessageBox.StandardButton.Yes:
                ev.ignore()
                return
            self.worker.stop()
            self.running.status = "stopped"
            self.store.save(self.running)
            self.thread.quit()
            self.thread.wait(3000)
        self.store.save_order(self.entries)
        ev.accept()


def main(argv=None) -> int:
    argv = sys.argv if argv is None else argv
    app = QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setDesktopFileName(APP_ID)
    icon = ROOT / "assets" / f"{APP_ID}.svg"
    if icon.exists():
        app.setWindowIcon(QIcon(str(icon)))
    app.setStyleSheet(STYLE)
    win = MainWindow()
    win.show()
    if len(argv) > 1:
        win.add_paths([Path(a) for a in argv[1:]])
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
