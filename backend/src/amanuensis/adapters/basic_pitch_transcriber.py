from functools import cached_property
from pathlib import Path
from threading import Lock

from basic_pitch import ICASSP_2022_MODEL_PATH
from basic_pitch.inference import Model, predict

from amanuensis.domain.instrument import Instrument
from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch


class BasicPitchTranscriber:
    def __init__(
        self,
        onset_threshold: float = 0.6,
        frame_threshold: float = 0.3,
        melodia_trick: bool = False,
    ) -> None:
        self._onset_threshold = onset_threshold
        self._frame_threshold = frame_threshold
        self._melodia_trick = melodia_trick
        self._lock = Lock()

    @cached_property
    def _model(self) -> Model:
        return Model(ICASSP_2022_MODEL_PATH)

    def transcribe(self, audio: Path, instrument: Instrument) -> list[Note]:
        with self._lock:
            _, _, events = predict(
                audio,
                self._model,
                onset_threshold=self._onset_threshold,
                frame_threshold=self._frame_threshold,
                melodia_trick=self._melodia_trick,
                minimum_frequency=instrument.lowest.frequency,
                maximum_frequency=instrument.highest.frequency,
            )
        return sorted(
            Note(float(start), float(end), Pitch(int(pitch)), float(amplitude))
            for start, end, pitch, amplitude, _ in events
        )
