from functools import cached_property
from pathlib import Path
from threading import Lock

from beat_this.inference import Audio2Beats
from beat_this.preprocessing import load_audio

from amanuensis.device import Device
from amanuensis.domain.beats import Beats


class BeatThisTracker:
    def __init__(self, device: Device) -> None:
        self._device = device
        self._lock = Lock()

    @cached_property
    def _model(self) -> Audio2Beats:
        return Audio2Beats(device=str(self._device))

    def track(self, audio: Path) -> Beats:
        signal, rate = load_audio(str(audio))
        with self._lock:
            beats, downbeats = self._model(signal, rate)
        return Beats(
            tuple(float(time) for time in beats),
            tuple(float(time) for time in downbeats),
            duration=len(signal) / rate,
        )
