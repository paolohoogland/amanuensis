from dataclasses import dataclass
from itertools import combinations, groupby

import numpy as np

from amanuensis.guitars.panning import StereoSpectrum, stereo_spectrum
from amanuensis.guitars.places import ANGLES, QUIETEST, SPARSENESS, loudest_tiles, pan_at

COARSE = ANGLES[::2]
APART = 4
TILES = 6000
BETTER = 0.925
PITCHES = (100.0, 1500.0)
MOMENT = 8
SOFTEST = 1e-3
SAME_NOTES = 0.4
CLOSER = 0.2
SHORTEST = 2

Three = tuple[float, float, float]


@dataclass(frozen=True)
class Heard:
    places: Three
    clear: bool
    same_sides: bool


@dataclass(frozen=True)
class Third:
    places: Three
    same_sides: bool


def listen(section: np.ndarray, rate: int) -> Heard | None:
    if np.mean(section**2) <= QUIETEST:
        return None
    spectrum = stereo_spectrum(section, rate)
    places, misfit = likeliest_three(spectrum)
    distances = [_distance(spectrum.left, spectrum.right, _angle(place)) for place in places]
    nearest = np.argmin(distances, axis=0)
    energy = spectrum.energy()
    left, middle, right = (
        _notes(energy * (nearest == index), spectrum.frequencies) for index in range(3)
    )
    sides = _likeness(left, right)
    beside = max(_likeness(left, middle), _likeness(middle, right))
    return Heard(places, misfit < BETTER, sides > SAME_NOTES and sides - beside > CLOSER)


def third_sounds(heard: list[Heard | None]) -> list[Third | None]:
    there = [each is not None and (each.clear or each.same_sides) for each in heard]
    for index in range(1, len(there) - 1):
        there[index] |= heard[index] is not None and there[index - 1] and there[index + 1]
    thirds: list[Third | None] = []
    for present, run in groupby(zip(there, heard, strict=True), key=lambda pair: pair[0]):
        members = [each for _, each in run]
        lasts = len(members) >= min(SHORTEST, len(heard))
        thirds += [_third_in(members) if present and lasts else None] * len(members)
    return thirds


def _third_in(run: list[Heard | None]) -> Third:
    heard = [each for each in run if each is not None]
    return Third(
        median_places([each.places for each in heard]), any(each.same_sides for each in heard)
    )


def median_places(places: list[Three]) -> Three:
    low, middle, high = np.median(places, axis=0)
    return float(low), float(middle), float(high)


def likeliest_three(spectrum: StereoSpectrum) -> tuple[Three, float]:
    left, right = loudest_tiles(spectrum)
    chosen = np.random.default_rng(0).permutation(len(left))[:TILES]
    left, right = left[chosen], right[chosen]
    level = np.hypot(np.abs(left), np.abs(right))
    weights = np.sqrt(level) / np.sqrt(level).sum()
    misfits = np.stack([(_distance(left, right, a) / level) ** SPARSENESS for a in COARSE])
    places = range(len(COARSE))
    two = min(
        float(np.minimum(misfits[low], misfits[high]) @ weights)
        for low, high in combinations(places, 2)
        if high - low >= APART
    )
    three, low, middle, high = min(
        _best_third(misfits, weights, low, middle)
        for low, middle in combinations(places[:-APART], 2)
        if middle - low >= APART
    )
    return (pan_at(COARSE[low]), pan_at(COARSE[middle]), pan_at(COARSE[high])), three / two


def _best_third(
    misfits: np.ndarray, weights: np.ndarray, low: int, middle: int
) -> tuple[float, int, int, int]:
    first = middle + APART
    costs = np.minimum(misfits[first:], np.minimum(misfits[low], misfits[middle])) @ weights
    best = int(np.argmin(costs))
    return float(costs[best]), low, middle, first + best


def _angle(place: float) -> float:
    return float(np.arctan2(1 + place, 1 - place))


def _distance(left: np.ndarray, right: np.ndarray, angle: float) -> np.ndarray:
    return np.asarray(np.abs(left * np.sin(angle) - right * np.cos(angle)))


def _notes(energy: np.ndarray, frequencies: np.ndarray) -> np.ndarray:
    lowest, highest = np.searchsorted(frequencies, PITCHES)
    pitches = np.round(12 * np.log2(frequencies[lowest:highest] / 440))
    starts = np.flatnonzero(np.diff(pitches, prepend=-np.inf))
    notes = np.add.reduceat(np.sqrt(energy[lowest:highest]), starts, axis=0)
    moments = notes.shape[1] // MOMENT
    notes = notes[:, : moments * MOMENT].reshape(len(notes), moments, MOMENT).mean(axis=2)
    loudness = np.log(notes + SOFTEST * notes.max() + np.finfo(float).tiny)
    return np.asarray(loudness - loudness.mean(axis=1, keepdims=True))


def _likeness(one: np.ndarray, other: np.ndarray) -> float:
    size = np.sqrt((one**2).sum() * (other**2).sum())
    return float((one * other).sum() / size) if size > 0 else 0.0
