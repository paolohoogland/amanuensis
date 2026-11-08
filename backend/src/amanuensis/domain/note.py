from dataclasses import dataclass

from amanuensis.domain.pitch import Pitch


@dataclass(frozen=True, order=True)
class Note:
    start: float
    end: float
    pitch: Pitch
    amplitude: float

    def __post_init__(self) -> None:
        if self.start < 0:
            raise ValueError(f"Note start {self.start} is negative")
        if self.end <= self.start:
            raise ValueError(f"Note end {self.end} is not after its start {self.start}")
        if not 0 <= self.amplitude <= 1:
            raise ValueError(f"Note amplitude {self.amplitude} is outside 0-1")

    @property
    def duration(self) -> float:
        return self.end - self.start
