from dataclasses import dataclass

import numpy as np
from scipy.signal import ShortTimeFFT
from scipy.signal.windows import hann

WINDOW = 4096
HOP = 1024
SILENCE = 1e-9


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
            (magnitude_right - magnitude_left) / (magnitude_right + magnitude_left + SILENCE)
        )

    def rebuild(self, weight: np.ndarray) -> np.ndarray:
        return self._signal(self.left * weight, self.right * weight)

    def unmix(self, low: float, high: float) -> tuple[np.ndarray, np.ndarray]:
        directions = np.array([pan_direction(low), pan_direction(high)])
        sources = np.tensordot(np.linalg.inv(directions.T), [self.left, self.right], axes=1)
        energies = np.abs(sources) ** 2
        cleaned = sources * energies / (energies.sum(axis=0) + SILENCE)
        first, second = (
            self._signal(source * left, source * right)
            for source, (left, right) in zip(cleaned, directions, strict=True)
        )
        return first, second

    def _signal(self, left: np.ndarray, right: np.ndarray) -> np.ndarray:
        channels = [self.transform.istft(channel, k1=self.length) for channel in (left, right)]
        return np.stack(channels, axis=1).astype(np.float32)


def stereo_spectrum(signal: np.ndarray, rate: int) -> StereoSpectrum:
    transform = ShortTimeFFT(hann(WINDOW, sym=False), hop=HOP, fs=rate)
    return StereoSpectrum(
        transform, transform.stft(signal[:, 0]), transform.stft(signal[:, 1]), len(signal)
    )


def pan_direction(pan: float) -> np.ndarray:
    direction = np.array([1 - pan, 1 + pan])
    return np.asarray(direction / np.linalg.norm(direction))


def pan_clusters(values: np.ndarray, weights: np.ndarray) -> tuple[float, float]:
    low, high = (float(value) for value in np.quantile(values, [0.25, 0.75]))
    for _ in range(50):
        below = values < (low + high) / 2
        if below.all() or not below.any():
            return low, low
        low = float(np.average(values[below], weights=weights[below]))
        high = float(np.average(values[~below], weights=weights[~below]))
    return low, high
