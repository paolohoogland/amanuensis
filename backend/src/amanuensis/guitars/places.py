from itertools import combinations

import numpy as np

from amanuensis.guitars.directions import ANGLES, SPARSENESS, loudest_tiles, pan_at
from amanuensis.guitars.likeness import attacks_are_alike, both_cover_all_pitches, pitch_bands
from amanuensis.guitars.panning import SILENCE, StereoSpectrum, stereo_spectrum
from amanuensis.guitars.timeline import is_silent, sections

SECTION = 30.0
AGREEMENT = 1 / 3
CLOSEST = 0.25
NEIGHBOURS = 3

Places = tuple[float, float]


def find_guitars(signal: np.ndarray, rate: int, section: float = SECTION) -> Places | None:
    if signal.shape[1] != 2:
        return None
    heard = [part for part in sections(signal, rate, section) if not is_silent(part)]
    pairs = [pair for part in heard if (pair := _pair_in(part, rate)) is not None]
    if not pairs or len(pairs) < AGREEMENT * len(heard):
        return None
    low, high = np.median(pairs, axis=0)
    return float(low), float(high)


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
    tiles = loudest_tiles(spectrum)
    misfits = [np.average(tiles.misfits(angle), weights=tiles.weights) for angle in ANGLES]
    cost = 2 / SPARSENESS * np.log(np.array(misfits) + SILENCE)

    def total(pair: tuple[int, int]) -> float:
        low, high = pair
        return float(cost[low] + cost[high] - 2 * np.log(np.sin(ANGLES[high] - ANGLES[low])))

    pairs = combinations(range(len(ANGLES)), 2)
    low, high = min((pair for pair in pairs if pair[1] - pair[0] > NEIGHBOURS), key=total)
    return pan_at(ANGLES[low]), pan_at(ANGLES[high])
