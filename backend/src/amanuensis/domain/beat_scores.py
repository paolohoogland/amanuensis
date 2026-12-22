from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True, eq=False)
class BeatScores:
    beat: np.ndarray
    bar_start: np.ndarray
    onset: np.ndarray
    rate: float

    def __post_init__(self) -> None:
        if not 0 < len(self.beat) == len(self.bar_start) == len(self.onset):
            raise ValueError("Every moment of a song needs beat, bar start and onset scores")

    @property
    def duration(self) -> float:
        return len(self.beat) / self.rate
