from functools import cached_property
from pathlib import Path
from threading import Lock

from muscriptor import NoteEndEvent, TranscriptionModel

from amanuensis.device import Device
from amanuensis.domain.instrument import Instrument
from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch

AMPLITUDE = 0.8
SHORTEST_NOTE = 0.01
INSTRUMENTS = {
    "acoustic_guitar": Instrument.GUITAR,
    "clean_electric_guitar": Instrument.GUITAR,
    "distorted_electric_guitar": Instrument.GUITAR,
    "acoustic_bass": Instrument.BASS,
    "electric_bass": Instrument.BASS,
}


class MuscriptorTranscriber:
    def __init__(self, device: Device, size: str = "medium") -> None:
        self._device = device
        self._size = size
        self._lock = Lock()
        self._songs: dict[Path, dict[Instrument, list[Note]]] = {}

    @cached_property
    def _model(self) -> TranscriptionModel:
        return TranscriptionModel.load_model(weights_path=self._size, device=str(self._device))

    def transcribe(self, song: Path, instrument: Instrument) -> list[Note]:
        with self._lock:
            if song not in self._songs:
                self._songs[song] = self._listen(song)
            return list(self._songs[song][instrument])

    def _listen(self, song: Path) -> dict[Instrument, list[Note]]:
        notes: dict[Instrument, list[Note]] = {instrument: [] for instrument in Instrument}
        for event in self._model.transcribe(song):
            if isinstance(event, NoteEndEvent) and event.start_event.instrument in INSTRUMENTS:
                notes[INSTRUMENTS[event.start_event.instrument]].append(_note(event))
        return {instrument: sorted(played) for instrument, played in notes.items()}


def _note(event: NoteEndEvent) -> Note:
    start = event.start_event.start_time
    end = max(event.end_time, start + SHORTEST_NOTE)
    return Note(start, end, Pitch(event.start_event.pitch), AMPLITUDE)
