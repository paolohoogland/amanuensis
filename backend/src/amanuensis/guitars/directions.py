from dataclasses import dataclass
from functools import cached_property

import numpy as np

from amanuensis.guitars.panning import StereoSpectrum

ANGLES = np.linspace(0, np.pi / 2, 61)
PITCHES = (100.0, 5000.0)
LOUDEST = 0.3
SPARSENESS = 0.5


@dataclass(frozen=True, eq=False)
class Tiles:
    left: np.ndarray
    right: np.ndarray

    @cached_property
    def level(self) -> np.ndarray:
        return np.asarray(np.hypot(np.abs(self.left), np.abs(self.right)))

    @cached_property
    def weights(self) -> np.ndarray:
        return np.asarray(np.sqrt(self.level))

    def misfits(self, angle: float) -> np.ndarray:
        return np.asarray((distance(self.left, self.right, angle) / self.level) ** SPARSENESS)

    def sample(self, count: int) -> "Tiles":
        chosen = np.random.default_rng(0).permutation(len(self.left))[:count]
        return Tiles(self.left[chosen], self.right[chosen])


def loudest_tiles(spectrum: StereoSpectrum) -> Tiles:
    lowest, highest = np.searchsorted(spectrum.frequencies, PITCHES)
    energy = spectrum.energy()[lowest:highest]
    loud = energy > np.quantile(energy, 1 - LOUDEST)
    return Tiles(spectrum.left[lowest:highest][loud], spectrum.right[lowest:highest][loud])


def distance(left: np.ndarray, right: np.ndarray, angle: float) -> np.ndarray:
    return np.asarray(np.abs(left * np.sin(angle) - right * np.cos(angle)))


def pan_at(angle: float) -> float:
    left, right = np.cos(angle), np.sin(angle)
    return float((right - left) / (right + left))


def angle_at(pan: float) -> float:
    return float(np.arctan2(1 + pan, 1 - pan))
