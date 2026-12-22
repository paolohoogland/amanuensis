from dataclasses import dataclass, field
from pathlib import Path
from threading import Lock
from typing import Protocol

from amanuensis.domain.instrument import Instrument
from amanuensis.domain.note import Note
from amanuensis.guitar_split import GUITAR
from amanuensis.separation import SeparationService, Status

GUITAR_PARTS = (f"{GUITAR}_1", f"{GUITAR}_2")
INSTRUMENTS = {
    "bass": Instrument.BASS,
    GUITAR: Instrument.GUITAR,
    **{part: Instrument.GUITAR for part in GUITAR_PARTS},
}


class Transcriber(Protocol):
    def transcribe(self, audio: Path, instrument: Instrument, isolated: bool) -> list[Note]: ...


@dataclass
class Transcription:
    stem: str
    instrument: Instrument
    status: Status = Status.QUEUED
    notes: list[Note] = field(default_factory=list)
    error: str | None = None


class TranscriptionService:
    def __init__(self, transcriber: Transcriber, separations: SeparationService) -> None:
        self._transcriber = transcriber
        self._separations = separations
        self._transcriptions: dict[tuple[str, str], Transcription] = {}
        self._one_at_a_time = Lock()

    def can_transcribe(self, stem: str) -> bool:
        return stem in INSTRUMENTS

    def submit(self, separation_id: str, stem: str) -> Transcription | None:
        separation = self._separations.get(separation_id)
        if separation is None or stem not in separation.stems or not self.can_transcribe(stem):
            return None
        return self._transcriptions.setdefault(
            (separation_id, stem), Transcription(stem, INSTRUMENTS[stem])
        )

    def run(self, separation_id: str, stem: str) -> None:
        with self._one_at_a_time:
            transcription = self._transcriptions[(separation_id, stem)]
            if transcription.status is Status.QUEUED:
                self._transcribe(separation_id, transcription)

    def get(self, separation_id: str, stem: str) -> Transcription | None:
        return self._transcriptions.get((separation_id, stem))

    def _transcribe(self, separation_id: str, transcription: Transcription) -> None:
        transcription.status = Status.RUNNING
        try:
            transcription.notes = self._transcriber.transcribe(
                self._audio(separation_id, transcription.stem),
                transcription.instrument,
                isolated=transcription.stem in GUITAR_PARTS,
            )
            transcription.status = Status.DONE
        except Exception as error:
            transcription.error = str(error)
            transcription.status = Status.FAILED

    def _audio(self, separation_id: str, stem: str) -> Path:
        path = (
            self._separations.audio_path(separation_id, stem)
            if stem in GUITAR_PARTS
            else self._separations.source_path(separation_id)
        )
        if path is None:
            raise FileNotFoundError(f"No audio for stem {stem}")
        return path
