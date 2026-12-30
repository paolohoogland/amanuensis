from itertools import combinations

import numpy as np
from scipy.signal import ShortTimeFFT
from scipy.signal.windows import hann

from amanuensis.guitars.panning import SILENCE, StereoSpectrum, stereo_spectrum

SECTION = 30.0
QUIETEST = 1e-6
AGREEMENT = 1 / 3
CLOSEST = 0.25
ALIKE = 0.2
FAINTEST = -20.0
MISSING_BANDS = 1
ECHO = 0.7
SPARSENESS = 0.5
PITCHES = (100.0, 5000.0)
LOUDEST = 0.3
ANGLES = np.linspace(0, np.pi / 2, 61)
NEIGHBOURS = 3
BANDS = np.geomspace(200, 5000, 17)
WINDOW = 1024
HOP = 128
RISE = 3

Places = tuple[float, float]


def find_guitars(signal: np.ndarray, rate: int, section: float = SECTION) -> Places | None:
    if signal.shape[1] != 2:
        return None
    heard = [part for part in sections(signal, rate, section) if np.mean(part**2) > QUIETEST]
    pairs = [pair for part in heard if (pair := _pair_in(part, rate)) is not None]
    if not pairs or len(pairs) < AGREEMENT * len(heard):
        return None
    low, high = np.median(pairs, axis=0)
    return float(low), float(high)


def sections(signal: np.ndarray, rate: int, seconds: float) -> list[np.ndarray]:
    return np.array_split(signal, max(1, round(len(signal) / (seconds * rate))))


def _pair_in(section: np.ndarray, rate: int) -> Places | None:
    spectrum = stereo_spectrum(section, rate)
    low, high = likeliest_places(spectrum)
    if high - low < CLOSEST:
        return None
    first, second = (pitch_bands(part, rate) for part in spectrum.unmix(low, high))
    if not both_cover_all_pitches(first, second) or attacks_are_alike(first, second, rate):
        return None
    return low, high


def likeliest_places(spectrum: StereoSpectrum) -> Places:
    left, right = loudest_tiles(spectrum)
    level = np.hypot(np.abs(left), np.abs(right))
    misfits = [
        np.average(
            (np.abs(left * np.sin(angle) - right * np.cos(angle)) / level) ** SPARSENESS,
            weights=np.sqrt(level),
        )
        for angle in ANGLES
    ]
    cost = 2 / SPARSENESS * np.log(np.array(misfits) + SILENCE)

    def total(pair: tuple[int, int]) -> float:
        low, high = pair
        return float(cost[low] + cost[high] - 2 * np.log(np.sin(ANGLES[high] - ANGLES[low])))

    pairs = combinations(range(len(ANGLES)), 2)
    low, high = min((pair for pair in pairs if pair[1] - pair[0] > NEIGHBOURS), key=total)
    return pan_at(ANGLES[low]), pan_at(ANGLES[high])


def loudest_tiles(spectrum: StereoSpectrum) -> tuple[np.ndarray, np.ndarray]:
    lowest, highest = np.searchsorted(spectrum.frequencies, PITCHES)
    energy = spectrum.energy()[lowest:highest]
    loud = energy > np.quantile(energy, 1 - LOUDEST)
    return spectrum.left[lowest:highest][loud], spectrum.right[lowest:highest][loud]


def pan_at(angle: float) -> float:
    left, right = np.cos(angle), np.sin(angle)
    return float((right - left) / (right + left))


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
    one, other = _attacks(first), _attacks(second)
    size = 2 * one.shape[1]
    together = (np.fft.rfft(one, size).conj() * np.fft.rfft(other, size)).sum(axis=0)
    likeness = np.fft.irfft(together, size) / np.sqrt((one**2).sum() * (other**2).sum())
    reach = int(ECHO * rate / HOP)
    return bool(max(likeness[:reach].max(), likeness[-reach:].max()) >= ALIKE)


def _attacks(bands: np.ndarray) -> np.ndarray:
    level = np.log10(bands / bands.max() + 1e-5)
    rise = np.maximum(level[:, RISE:] - level[:, :-RISE], 0)
    return np.asarray(rise - rise.mean(axis=1, keepdims=True))
