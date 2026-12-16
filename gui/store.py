"""Where the desktop app keeps its transcripts between runs.

Each finished recording is one ``<id>.json`` file in the app's data folder holding
the transcript plus what the user changed (speaker names, corrected text), and
``library.json`` lists them in order. Nothing is written next to the user's audio.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from transcriber.model import Transcript


def data_dir() -> Path:
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    d = Path(base) / "audio-transcriber"
    d.mkdir(parents=True, exist_ok=True)
    return d


@dataclass
class Entry:
    """One recording in the app's list."""

    path: str
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    added: float = field(default_factory=time.time)
    status: str = "queued"          # queued | running | done | failed | stopped
    error: str = ""
    note: str = ""                  # e.g. why speaker labels are missing
    options: dict = field(default_factory=dict)   # language/accuracy/speakers used
    names: dict = field(default_factory=dict)     # "Speaker 1" -> "Ana"
    edited: list = field(default_factory=list)    # indexes of segments the user changed
    transcript: Optional[Transcript] = None

    @property
    def name(self) -> str:
        return Path(self.path).name

    def display_speaker(self, label: Optional[str]) -> str:
        if not label:
            return ""
        return self.names.get(label) or label

    def named_transcript(self) -> Transcript:
        """A copy of the transcript with the user's speaker names applied (for export)."""
        t = Transcript.from_dict(self.transcript.to_dict())
        for s in t.segments:
            s.speaker = self.display_speaker(s.speaker) or None
            for w in s.words:
                w.speaker = self.display_speaker(w.speaker) or None
        return t


class Store:
    def __init__(self, root: Optional[Path] = None):
        self.root = Path(root) if root else data_dir()
        self.root.mkdir(parents=True, exist_ok=True)
        self.index = self.root / "library.json"

    def load(self) -> list[Entry]:
        try:
            ids = json.loads(self.index.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        out = []
        for i in ids:
            try:
                d = json.loads((self.root / f"{i}.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            e = Entry(path=d["path"], id=i, added=d.get("added", 0), status=d.get("status", "done"),
                      error=d.get("error", ""), note=d.get("note", ""),
                      options=d.get("options", {}), names=d.get("names", {}),
                      edited=d.get("edited", []))
            if d.get("transcript"):
                e.transcript = Transcript.from_dict(d["transcript"])
            if e.status in ("queued", "running"):   # app closed mid-way
                e.status = "stopped"
            out.append(e)
        return out

    def save(self, e: Entry) -> None:
        d = {"path": e.path, "added": e.added, "status": e.status, "error": e.error,
             "note": e.note, "options": e.options, "names": e.names, "edited": e.edited,
             "transcript": e.transcript.to_dict() if e.transcript else None}
        tmp = self.root / f"{e.id}.json.tmp"
        tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.root / f"{e.id}.json")

    def save_order(self, entries: list[Entry]) -> None:
        tmp = self.root / "library.json.tmp"
        tmp.write_text(json.dumps([e.id for e in entries]), encoding="utf-8")
        tmp.replace(self.index)

    def delete(self, e: Entry) -> None:
        (self.root / f"{e.id}.json").unlink(missing_ok=True)
