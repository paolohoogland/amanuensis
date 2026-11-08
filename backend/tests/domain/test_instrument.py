import pytest

from amanuensis.domain.instrument import Instrument
from amanuensis.domain.pitch import Pitch


@pytest.mark.parametrize(
    ("instrument", "lowest", "highest"),
    [(Instrument.GUITAR, "B1", "E6"), (Instrument.BASS, "B0", "G4")],
)
def test_knows_its_playable_range(instrument: Instrument, lowest: str, highest: str) -> None:
    assert instrument.lowest == Pitch.from_name(lowest)
    assert instrument.highest == Pitch.from_name(highest)
