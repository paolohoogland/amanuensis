from functools import cached_property
from pathlib import Path
from threading import Lock

import torch
from beat_this.inference import Audio2Frames
from beat_this.preprocessing import load_audio

from amanuensis.device import Device
from amanuensis.domain.beat_scores import BeatScores

FRAMES_PER_SECOND = 50


class BeatThisTracker:
    def __init__(self, device: Device) -> None:
        self._device = device
        self._lock = Lock()

    @cached_property
    def _model(self) -> Audio2Frames:
        return Audio2Frames(device=str(self._device))

    def track(self, audio: Path) -> BeatScores:
        signal, rate = load_audio(str(audio))
        with self._lock:
            spectrogram = self._model.signal2spect(signal, rate)
            tracks = (*self._model.spect2frames(spectrogram), onset_strength(spectrogram))
            beat, bar_start, onset = (track.cpu().double().numpy() for track in tracks)
        return BeatScores(beat, bar_start, onset, FRAMES_PER_SECOND)


def onset_strength(spectrogram: torch.Tensor) -> torch.Tensor:
    rise = spectrogram.diff(dim=0, prepend=spectrogram[:1])
    return rise.clamp(min=0).mean(dim=1)
