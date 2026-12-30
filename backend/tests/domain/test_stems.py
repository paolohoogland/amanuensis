import pytest

from amanuensis.domain.instrument import Instrument
from amanuensis.domain.stems import guitar_names, instrument_of


def test_numbers_the_guitars_from_one() -> None:
    assert guitar_names(2) == ["guitar_1", "guitar_2"]


@pytest.mark.parametrize(
    ("stem", "instrument"),
    [
        ("bass", Instrument.BASS),
        ("guitar", Instrument.GUITAR),
        ("guitar_1", Instrument.GUITAR),
        ("guitar_3", Instrument.GUITAR),
        ("guitar_4", None),
        ("drums", None),
    ],
)
def test_knows_which_instrument_a_stem_holds(stem: str, instrument: Instrument | None) -> None:
    assert instrument_of(stem) is instrument
