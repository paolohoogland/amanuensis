from pathlib import Path
from typing import Protocol

from amanuensis.domain.beat_scores import BeatScores
from amanuensis.domain.instrument import Instrument
from amanuensis.domain.note import Note


class Separator(Protocol):
    def separate(self, source: Path, target: Path) -> list[str]: ...


class Transcriber(Protocol):
    def transcribe(self, audio: Path, instrument: Instrument) -> list[Note]: ...


class BeatTracker(Protocol):
    def track(self, audio: Path) -> BeatScores: ...
