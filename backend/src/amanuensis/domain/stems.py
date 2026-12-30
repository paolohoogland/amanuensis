from amanuensis.domain.instrument import Instrument

BASS = "bass"
GUITAR = "guitar"
MOST_GUITARS = 3


def guitar_names(count: int) -> list[str]:
    return [f"{GUITAR}_{number}" for number in range(1, count + 1)]


INSTRUMENTS = {
    BASS: Instrument.BASS,
    **dict.fromkeys([GUITAR, *guitar_names(MOST_GUITARS)], Instrument.GUITAR),
}


def instrument_of(stem: str) -> Instrument | None:
    return INSTRUMENTS.get(stem)
