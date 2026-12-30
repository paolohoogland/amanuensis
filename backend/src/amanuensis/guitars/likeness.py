import numpy as np
from scipy.signal import ShortTimeFFT
from scipy.signal.windows import hann

from amanuensis.guitars.panning import SILENCE

WINDOW = 1024
HOP = 128
BANDS = np.geomspace(200, 5000, 17)
FAINTEST = -20.0
MISSING_BANDS = 1
RISE = 3
ECHO = 0.7
ALIKE = 0.2


def pitch_bands(sound: np.ndarray, rate: int) -> np.ndarray:
    transform = ShortTimeFFT(hann(WINDOW, sym=False), hop=HOP, fs=rate)
    energy = np.abs(transform.stft(sound.sum(axis=1))) ** 2
    edges = np.searchsorted(transform.f, BANDS)
    return np.add.reduceat(energy, edges, axis=0)[:-1]


def both_cover_all_pitches(first: np.ndarray, second: np.ndarray) -> bool:
    totals = np.stack([first.sum(axis=1), second.sum(axis=1)])
    totals = totals.reshape(2, -1, 2).sum(axis=2) + SILENCE
    shares = 10 * np.log10(totals / totals.sum(axis=0))
    return bool(np.sort(shares, axis=1)[:, MISSING_BANDS].min() >= FAINTEST)


def attacks_are_alike(first: np.ndarray, second: np.ndarray, rate: int) -> bool:
    return attack_likeness(attacks(first), attacks(second), rate) >= ALIKE


def attacks(bands: np.ndarray) -> np.ndarray:
    level = np.log10(bands / bands.max() + 1e-5)
    rise = np.maximum(level[:, RISE:] - level[:, :-RISE], 0)
    return np.asarray(rise - rise.mean(axis=1, keepdims=True))


def attack_likeness(one: np.ndarray, other: np.ndarray, rate: int) -> float:
    size = 2 * one.shape[1]
    together = (np.fft.rfft(one, size).conj() * np.fft.rfft(other, size)).sum(axis=0)
    likeness = np.fft.irfft(together, size) / np.sqrt((one**2).sum() * (other**2).sum())
    reach = int(ECHO * rate / HOP)
    return float(max(likeness[:reach].max(), likeness[-reach:].max()))
