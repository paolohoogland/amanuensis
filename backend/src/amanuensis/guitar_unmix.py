from dataclasses import dataclass

import numpy as np
from scipy.ndimage import uniform_filter, uniform_filter1d

from amanuensis.panning import HOP, pan_direction, stereo_spectrum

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
    signal: np.ndarray, rate: int, low: float, high: float, block: int = BLOCK
) -> tuple[np.ndarray, np.ndarray]:
    spreads = guitar_spread(low), guitar_spread(high)
    first, second = np.zeros((2, *signal.shape), dtype=np.float32)
    for start in range(0, len(signal), block):
        begin = max(start - MARGIN, 0)
        parts = _unmix_block(signal[begin : start + block + MARGIN], rate, spreads)
        for guitar, part in zip((first, second), parts, strict=True):
            piece = part[start - begin :][:block]
            guitar[start : start + len(piece)] = piece
    return _return_rests(first, second, rate)


def _unmix_block(signal: np.ndarray, rate: int, spreads: tuple[Spread, Spread]) -> list[np.ndarray]:
    spectrum = stereo_spectrum(signal, rate)
    sound = np.stack([spectrum.left, spectrum.right]).astype(np.complex64)
    powers = _first_guess(sound, spreads)
    for _ in range(ROUNDS):
        powers = _refine(sound, spreads, powers)
    heard = _mixture(spreads, powers).inverse().apply(sound)
    parts = [(spread * power).apply(heard) for spread, power in zip(spreads, powers, strict=True)]
    return [spectrum.signal(*part) for part in _return_leaks(*parts)]


def _first_guess(sound: np.ndarray, spreads: tuple[Spread, Spread]) -> list[np.ndarray]:
    energy = _energy(sound)
    first, second = (spread.inverse().energy(sound) + FLOOR for spread in spreads)
    share = second / (first + second)
    return [_smooth(energy * share) + FLOOR, _smooth(energy * (1 - share)) + FLOOR]


def _refine(
    sound: np.ndarray, spreads: tuple[Spread, Spread], powers: list[np.ndarray]
) -> list[np.ndarray]:
    inverse = _mixture(spreads, powers).inverse()
    heard = inverse.apply(sound)
    return [
        np.maximum(
            _smooth(power + power**2 / 2 * (spread.energy(heard) - inverse.overlap(spread))),
            FLOOR,
        )
        for spread, power in zip(spreads, powers, strict=True)
    ]


def _return_leaks(first: np.ndarray, second: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    first_level, second_level = (_smooth(_energy(part)) + FLOOR for part in (first, second))
    return _share_out(
        first,
        second,
        first_level / (first_level + LEAK * second_level),
        second_level / (second_level + LEAK * first_level),
    )


def _return_rests(
    first: np.ndarray, second: np.ndarray, rate: int
) -> tuple[np.ndarray, np.ndarray]:
    step = round(STEP * rate)
    first_level, second_level = (_loudness(part, step) for part in (first, second))
    moments = (np.arange(len(first_level)) + 0.5) * step

    def playing(own: np.ndarray, other: np.ndarray) -> np.ndarray:
        kept = own**2 / (own**2 + (RESTING * other) ** 2)
        return np.interp(np.arange(len(first)), moments, kept).astype(np.float32)[:, None]

    return _share_out(
        first, second, playing(first_level, second_level), playing(second_level, first_level)
    )


def _loudness(sound: np.ndarray, step: int) -> np.ndarray:
    energy = np.add.reduceat((sound**2).sum(axis=1), np.arange(0, len(sound), step))
    return np.asarray(uniform_filter1d(energy, round(REST / STEP)) + FLOOR)


def _share_out(
    first: np.ndarray, second: np.ndarray, first_kept: np.ndarray, second_kept: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    return (
        first_kept * first + (1 - second_kept) * second,
        second_kept * second + (1 - first_kept) * first,
    )


def _mixture(spreads: tuple[Spread, Spread], powers: list[np.ndarray]) -> Spread:
    return spreads[0] * powers[0] + spreads[1] * powers[1] + NOISE


def _energy(sound: np.ndarray) -> np.ndarray:
    return np.asarray((np.abs(sound) ** 2).sum(axis=0))


def _smooth(power: np.ndarray) -> np.ndarray:
    return np.asarray(uniform_filter(power, NEIGHBOURS))
