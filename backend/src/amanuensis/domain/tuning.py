from dataclasses import dataclass
from typing import Self

from amanuensis.domain.pitch import Pitch

LAST_FRET = 24


@dataclass(frozen=True, order=True)
class Position:
    string: int
    fret: int


@dataclass(frozen=True)
class Tuning:
    strings: tuple[Pitch, ...]

    def __post_init__(self) -> None:
        if not self.strings:
            raise ValueError("A tuning needs at least one string")

    @classmethod
    def from_names(cls, *lowest_to_highest: str) -> Self:
        return cls(tuple(Pitch.from_name(name) for name in reversed(lowest_to_highest)))

    def positions(self, pitch: Pitch) -> list[Position]:
        return [
            Position(string, pitch.midi - open_string.midi)
            for string, open_string in enumerate(self.strings, start=1)
            if 0 <= pitch.midi - open_string.midi <= LAST_FRET
        ]

    def pitch_at(self, position: Position) -> Pitch:
        return Pitch(self.strings[position.string - 1].midi + position.fret)


STANDARD = Tuning.from_names("E2", "A2", "D3", "G3", "B3", "E4")
DROP_D = Tuning.from_names("D2", "A2", "D3", "G3", "B3", "E4")
STANDARD_BASS = Tuning.from_names("E1", "A1", "D2", "G2")
DROP_D_BASS = Tuning.from_names("D1", "A1", "D2", "G2")
