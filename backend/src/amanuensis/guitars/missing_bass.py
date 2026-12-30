from itertools import groupby

import numpy as np

from amanuensis.guitars.places import QUIETEST, sections
from amanuensis.guitars.sections import SECTION

GONE = 0.1


def missing_bass(
    third: np.ndarray,
    bass: np.ndarray,
    guitars: np.ndarray,
    rate: int,
    section: float = SECTION,
) -> np.ndarray:
    found = np.zeros_like(third)
    parts = sections(third, rate, section)
    gone = _is_gone(bass, guitars, rate, section)
    start = 0
    for heard, run in groupby(zip(parts, gone, strict=True), key=lambda each: bool(each[0].any())):
        stretch = list(run)
        end = start + sum(len(part) for part, _ in stretch)
        if heard and any(missing for _, missing in stretch):
            found[start:end] = third[start:end]
        start = end
    return found


def _is_gone(bass: np.ndarray, guitars: np.ndarray, rate: int, section: float) -> list[bool]:
    levels = [_levels(sound, rate, section) for sound in (bass, guitars)]
    shares = levels[0] / np.maximum(levels[1], QUIETEST)
    playing = (levels[0] > QUIETEST) & (levels[1] > QUIETEST)
    if not playing.any():
        return [False] * len(shares)
    gone = shares < GONE * np.median(shares[playing])
    there = np.flatnonzero(playing & ~gone)
    return [bool(gone[index]) and there[0] < index < there[-1] for index in range(len(gone))]


def _levels(sound: np.ndarray, rate: int, section: float) -> np.ndarray:
    return np.array([np.mean(part**2) for part in sections(sound, rate, section)])
