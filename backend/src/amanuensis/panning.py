from dataclasses import dataclass

import numpy as np
from scipy.signal import ShortTimeFFT
from scipy.signal.windows import hann

WINDOW = 4096
HOP = 1024


@dataclass(frozen=True)
class StereoSpectrum:
    transform: ShortTimeFFT
    left: np.ndarray
    right: np.ndarray
    length: int

    @property
    def times(self) -> np.ndarray:
        return self.transform.t(self.length)

    @property
    def frequencies(self) -> np.ndarray:
        return self.transform.f

    def energy(self) -> np.ndarray:
        return np.asarray(np.abs(self.left) ** 2 + np.abs(self.right) ** 2)

    def pan(self) -> np.ndarray:
        magnitude_left, magnitude_right = np.abs(self.left), np.abs(self.right)
        return np.asarray(
            (magnitude_right - magnitude_left) / (magnitude_right + magnitude_left + 1e-9)
        )

    def rebuild(self, weight: np.ndarray) -> np.ndarray:
        channels = [
            self.transform.istft(spectrum * weight, k1=self.length)
            for spectrum in (self.left, self.right)
        ]
        return np.stack(channels, axis=1).astype(np.float32)


def stereo_spectrum(signal: np.ndarray, rate: int) -> StereoSpectrum:
    transform = ShortTimeFFT(hann(WINDOW, sym=False), hop=HOP, fs=rate)
    return StereoSpectrum(
        transform, transform.stft(signal[:, 0]), transform.stft(signal[:, 1]), len(signal)
    )


def pan_clusters(values: np.ndarray, weights: np.ndarray) -> tuple[float, float]:
    low, high = (float(value) for value in np.quantile(values, [0.25, 0.75]))
    for _ in range(50):
        below = values < (low + high) / 2
        if below.all() or not below.any():
            return low, low
        low = float(np.average(values[below], weights=weights[below]))
        high = float(np.average(values[~below], weights=weights[~below]))
    return low, high
