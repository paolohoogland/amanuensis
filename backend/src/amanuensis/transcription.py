from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from amanuensis.audio_io import read_wav
from amanuensis.domain.instrument import Instrument
from amanuensis.domain.note import Note
from amanuensis.guitar_assignment import assign_by_pan
from amanuensis.guitar_split import GUITAR
from amanuensis.separation import SeparationService, Status

GUITAR_PARTS = (f"{GUITAR}_1", f"{GUITAR}_2")
INSTRUMENTS = {
    "bass": Instrument.BASS,
    GUITAR: Instrument.GUITAR,
    **{part: Instrument.GUITAR for part in GUITAR_PARTS},
}


class Transcriber(Protocol):
    def transcribe(self, song: Path, instrument: Instrument) -> list[Note]: ...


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
        transcription = self._transcriptions[(separation_id, stem)]
        if transcription.status is not Status.QUEUED:
            return
        transcription.status = Status.RUNNING
        try:
            if stem in GUITAR_PARTS:
                self._transcribe_guitar_parts(separation_id)
            else:
                transcription.notes = self._transcribe(separation_id, stem)
                transcription.status = Status.DONE
        except Exception as error:
            transcription.error = str(error)
            transcription.status = Status.FAILED

    def get(self, separation_id: str, stem: str) -> Transcription | None:
        return self._transcriptions.get((separation_id, stem))

    def _transcribe(self, separation_id: str, stem: str) -> list[Note]:
        song = self._separations.source_path(separation_id)
        if song is None:
            raise FileNotFoundError(f"No song for separation {separation_id}")
        return self._transcriber.transcribe(song, INSTRUMENTS[stem])

    def _transcribe_guitar_parts(self, separation_id: str) -> None:
        notes = self._transcribe(separation_id, GUITAR)
        rate, signal = read_wav(self._audio(separation_id, GUITAR))
        for stem, part in zip(GUITAR_PARTS, assign_by_pan(notes, signal, rate), strict=True):
            transcription = self._transcriptions.setdefault(
                (separation_id, stem), Transcription(stem, Instrument.GUITAR)
            )
            transcription.notes = part
            transcription.status = Status.DONE

    def _audio(self, separation_id: str, stem: str) -> Path:
        path = self._separations.audio_path(separation_id, stem)
        if path is None:
            raise FileNotFoundError(f"No audio for stem {stem}")
        return path
