from enum import StrEnum

from amanuensis.domain.pitch import Pitch


class Instrument(StrEnum):
    GUITAR = "guitar"
    BASS = "bass"

    @property
    def lowest(self) -> Pitch:
        return RANGES[self][0]

    @property
    def highest(self) -> Pitch:
        return RANGES[self][1]


RANGES = {
    Instrument.GUITAR: (Pitch.from_name("B1"), Pitch.from_name("E6")),
    Instrument.BASS: (Pitch.from_name("B0"), Pitch.from_name("G4")),
}
