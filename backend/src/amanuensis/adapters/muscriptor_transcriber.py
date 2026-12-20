from functools import cached_property
from pathlib import Path
from threading import Lock

from muscriptor import NoteEndEvent, TranscriptionModel

from amanuensis.audio_io import read_wav
from amanuensis.device import Device
from amanuensis.domain.instrument import Instrument
from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch
from amanuensis.note_filters import audible_notes, merge_unisons

AMPLITUDE = 0.8
SHORTEST_NOTE = 0.01
INSTRUMENTS = {
    "acoustic_guitar": Instrument.GUITAR,
    "clean_electric_guitar": Instrument.GUITAR,
    "distorted_electric_guitar": Instrument.GUITAR,
    "acoustic_bass": Instrument.BASS,
    "electric_bass": Instrument.BASS,
}
GUITARS = [name for name, kind in INSTRUMENTS.items() if kind is Instrument.GUITAR]


class MuscriptorTranscriber:
    def __init__(self, device: Device, size: str = "medium") -> None:
        self._device = device
        self._size = size
        self._lock = Lock()
        self._heard: dict[Path, dict[Instrument, list[Note]]] = {}

    @cached_property
    def _model(self) -> TranscriptionModel:
        return TranscriptionModel.load_model(weights_path=self._size, device=str(self._device))

    def transcribe(self, audio: Path, instrument: Instrument, isolated: bool) -> list[Note]:
        with self._lock:
            if audio not in self._heard:
                self._heard[audio] = self._listen(audio, isolated)
            return list(self._heard[audio][instrument])

    def _listen(self, audio: Path, isolated: bool) -> dict[Instrument, list[Note]]:
        notes: dict[Instrument, list[Note]] = {instrument: [] for instrument in Instrument}
        for event in self._model.transcribe(audio, instruments=GUITARS if isolated else None):
            if isinstance(event, NoteEndEvent) and event.start_event.instrument in INSTRUMENTS:
                notes[INSTRUMENTS[event.start_event.instrument]].append(_note(event))
        if isolated:
            rate, signal = read_wav(audio)
            notes = {kind: audible_notes(played, signal, rate) for kind, played in notes.items()}
        return {instrument: merge_unisons(played) for instrument, played in notes.items()}


def _note(event: NoteEndEvent) -> Note:
    start = event.start_event.start_time
    end = max(event.end_time, start + SHORTEST_NOTE)
    return Note(start, end, Pitch(event.start_event.pitch), AMPLITUDE)
