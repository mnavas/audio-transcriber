"""Offline Whisper transcription via faster-whisper (CTranslate2).

The ``faster_whisper`` import is deferred to :meth:`_load` so importing this module
does not require the ML stack to be installed.
"""

from __future__ import annotations

from typing import Callable, Optional

from ..config import Config
from ..model import Segment, Transcript, Word
from .base import TranscriptionBackend


class Cancelled(Exception):
    """Raised when a transcription is stopped part-way."""


class FasterWhisperBackend(TranscriptionBackend):
    def __init__(self, config: Config):
        self.config = config.resolve()
        self._model = None

    def _load(self):
        if self._model is None:
            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:  # pragma: no cover - env-dependent
                raise RuntimeError(
                    "faster-whisper is not installed. Install the ML extras:\n"
                    "  pip install -r requirements.txt"
                ) from exc
            self._model = WhisperModel(
                self.config.model,
                device=self.config.device,
                compute_type=self.config.compute_type,
            )
        return self._model

    def transcribe(self, wav_path: str, language: Optional[str] = None,
                   on_segment: Optional[Callable[[Segment, float], None]] = None,
                   should_stop: Optional[Callable[[], bool]] = None) -> Transcript:
        """on_segment(segment, fraction_done) is called as each segment is
        recognised; should_stop() returning True raises Cancelled."""
        model = self._load()
        lang = language or self.config.language  # None => auto-detect
        from ..audio import read_wav

        samples, _rate = read_wav(wav_path)   # 16 kHz mono from decode_to_wav
        segments_iter, info = model.transcribe(
            samples[0],
            language=lang,
            word_timestamps=True,
            vad_filter=True,  # drop long silences; helps conversational audio
        )

        total = getattr(info, "duration", None) or 0.0
        segments: list[Segment] = []
        for seg in segments_iter:
            if should_stop and should_stop():
                raise Cancelled()
            words = [
                Word(start=w.start, end=w.end, text=w.word, probability=w.probability)
                for w in (seg.words or [])
            ]
            s = Segment(start=seg.start, end=seg.end, text=seg.text.strip(), words=words)
            segments.append(s)
            if on_segment:
                on_segment(s, min(1.0, seg.end / total) if total else 0.0)

        return Transcript(
            language=info.language,
            segments=segments,
            duration=getattr(info, "duration", None),
            model=self.config.model,
        )
