from pathlib import Path

import numpy as np

from amanuensis.audio_io import read_wav, write_wav
from amanuensis.panning import pan_clusters, stereo_spectrum
from amanuensis.separation import Separator

SHARPNESS = 8.0
MIN_SPREAD = 0.4
GUITAR = "guitar"


def split_by_panning(
    signal: np.ndarray,
    rate: int,
    sharpness: float = SHARPNESS,
    min_spread: float = MIN_SPREAD,
) -> tuple[np.ndarray, np.ndarray] | None:
    if signal.shape[1] != 2:
        return None
    spectrum = stereo_spectrum(signal, rate)
    energy, pan = spectrum.energy(), spectrum.pan()
    loud = energy > np.quantile(energy, 0.5)
    if not loud.any():
        return None
    low, high = pan_clusters(pan[loud], energy[loud])
    if high - low < min_spread:
        return None
    mask = 1 / (1 + np.exp(sharpness * (pan - (low + high) / 2)))
    return spectrum.rebuild(mask), spectrum.rebuild(1 - mask)


class GuitarSplitter:
    def __init__(self, inner: Separator) -> None:
        self._inner = inner

    def separate(self, source: Path, target: Path) -> list[str]:
        stems = self._inner.separate(source, target)
        if GUITAR not in stems:
            return stems
        rate, signal = read_wav(target / f"{GUITAR}.wav")
        split = split_by_panning(signal, rate)
        if split is None:
            return stems
        names = [f"{GUITAR}_1", f"{GUITAR}_2"]
        for name, part in zip(names, split, strict=True):
            write_wav(target / f"{name}.wav", rate, part)
        index = stems.index(GUITAR)
        return [*stems[:index], *names, *stems[index + 1 :]]
