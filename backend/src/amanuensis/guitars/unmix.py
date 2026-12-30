from collections.abc import Sequence
from dataclasses import dataclass
from functools import reduce
from operator import add

import numpy as np
from scipy.ndimage import uniform_filter, uniform_filter1d

from amanuensis.guitars.panning import HOP, pan_direction, stereo_spectrum

BLOCK = 1000 * HOP
MARGIN = 16 * HOP
WIDTH = 0.02
ROUNDS = 6
NEIGHBOURS = 3
LEAK = 0.1
RESTING = 10**-2.1
REST = 1.0
STEP = 0.01
FLOOR = 1e-9

Parts = list[np.ndarray]


@dataclass(frozen=True)
class Spread:
    left: np.ndarray
    right: np.ndarray
    shared: np.ndarray

    def __add__(self, other: "Spread") -> "Spread":
        return Spread(self.left + other.left, self.right + other.right, self.shared + other.shared)

    def __mul__(self, power: np.ndarray) -> "Spread":
        return Spread(self.left * power, self.right * power, self.shared * power)

    def inverse(self) -> "Spread":
        size = self.left * self.right - self.shared**2
        return Spread(self.right / size, self.left / size, -self.shared / size)

    def apply(self, sound: np.ndarray) -> np.ndarray:
        left, right = sound
        return np.stack(
            [self.left * left + self.shared * right, self.shared * left + self.right * right]
        )

    def energy(self, sound: np.ndarray) -> np.ndarray:
        left, right = sound
        together = (left * right.conj()).real
        return np.asarray(
            self.left * np.abs(left) ** 2
            + self.right * np.abs(right) ** 2
            + 2 * self.shared * together
        )

    def overlap(self, other: "Spread") -> np.ndarray:
        return np.asarray(
            self.left * other.left + self.right * other.right + 2 * self.shared * other.shared
        )


def _spread(left: float, right: float, shared: float) -> Spread:
    return Spread(*np.array([left, right, shared], dtype=np.float32))


NOISE = _spread(FLOOR, FLOOR, 0)


def guitar_spread(pan: float) -> Spread:
    left, right = pan_direction(pan)
    point, around = 1 - WIDTH, WIDTH / 2
    return _spread(point * left**2 + around, point * right**2 + around, point * left * right)


def unmix_guitars(
    signal: np.ndarray, rate: int, places: Sequence[float], block: int = BLOCK
) -> Parts:
    spreads = [guitar_spread(place) for place in places]
    guitars = [np.zeros(signal.shape, dtype=np.float32) for _ in places]
    for start in range(0, len(signal), block):
        begin = max(start - MARGIN, 0)
        parts = _unmix_block(signal[begin : start + block + MARGIN], rate, spreads)
        for guitar, part in zip(guitars, parts, strict=True):
            piece = part[start - begin :][:block]
            guitar[start : start + len(piece)] = piece
    return _return_rests(guitars, rate)


def _unmix_block(signal: np.ndarray, rate: int, spreads: list[Spread]) -> Parts:
    spectrum = stereo_spectrum(signal, rate)
    sound = np.stack([spectrum.left, spectrum.right]).astype(np.complex64)
    powers = _first_guess(sound, spreads)
    for _ in range(ROUNDS):
        powers = _refine(sound, spreads, powers)
    heard = _mixture(spreads, powers).inverse().apply(sound)
    parts = [(spread * power).apply(heard) for spread, power in zip(spreads, powers, strict=True)]
    return [spectrum.signal(*part) for part in _return_leaks(parts)]


def _first_guess(sound: np.ndarray, spreads: list[Spread]) -> Parts:
    energy = _energy(sound)
    fits = [1 / (spread.inverse().energy(sound) + FLOOR) for spread in spreads]
    total = reduce(add, fits)
    return [_smooth(energy * fit / total) + FLOOR for fit in fits]


def _refine(sound: np.ndarray, spreads: list[Spread], powers: Parts) -> Parts:
    inverse = _mixture(spreads, powers).inverse()
    heard = inverse.apply(sound)
    return [
        np.maximum(
            _smooth(power + power**2 / 2 * (spread.energy(heard) - inverse.overlap(spread))),
            FLOOR,
        )
        for spread, power in zip(spreads, powers, strict=True)
    ]


def _mixture(spreads: list[Spread], powers: Parts) -> Spread:
    mixture = NOISE
    for spread, power in zip(spreads, powers, strict=True):
        mixture += spread * power
    return mixture


def _return_leaks(parts: Parts) -> Parts:
    levels = [_smooth(_energy(part)) + FLOOR for part in parts]
    total = reduce(add, levels)
    kept = [level / (level + LEAK * (total - level)) for level in levels]
    return _share_out(parts, kept, levels)


def _return_rests(guitars: Parts, rate: int) -> Parts:
    step = round(STEP * rate)
    levels = [_loudness(guitar, step) for guitar in guitars]
    total = reduce(add, levels)
    kept = [level**2 / (level**2 + (RESTING * (total - level)) ** 2) for level in levels]
    moments = (np.arange(len(total)) + 0.5) * step
    times = np.arange(len(guitars[0]))

    def spread_out(values: np.ndarray) -> np.ndarray:
        return np.asarray(np.interp(times, moments, values), dtype=np.float32)[:, None]

    return _share_out(guitars, [*map(spread_out, kept)], [*map(spread_out, levels)])


def _loudness(sound: np.ndarray, step: int) -> np.ndarray:
    energy = np.add.reduceat((sound**2).sum(axis=1), np.arange(0, len(sound), step))
    return np.asarray(uniform_filter1d(energy, round(REST / STEP)) + FLOOR)


def _share_out(parts: Parts, kept: Parts, levels: Parts) -> Parts:
    total = reduce(add, levels)
    given = [
        (1 - keep) * part / np.maximum(total - level, FLOOR)
        for part, keep, level in zip(parts, kept, levels, strict=True)
    ]
    everything = reduce(add, given)
    return [
        keep * part + level * (everything - own)
        for part, keep, level, own in zip(parts, kept, levels, given, strict=True)
    ]


def _energy(sound: np.ndarray) -> np.ndarray:
    return np.asarray((np.abs(sound) ** 2).sum(axis=0))


def _smooth(power: np.ndarray) -> np.ndarray:
    return np.asarray(uniform_filter(power, NEIGHBOURS))
