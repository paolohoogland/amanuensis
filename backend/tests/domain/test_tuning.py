import pytest

from amanuensis.domain.pitch import Pitch
from amanuensis.domain.tuning import DROP_D, STANDARD, Position, Tuning


def test_finds_every_place_to_play_a_note() -> None:
    assert STANDARD.positions(Pitch.from_name("E4")) == [
        Position(string=1, fret=0),
        Position(string=2, fret=5),
        Position(string=3, fret=9),
        Position(string=4, fret=14),
        Position(string=5, fret=19),
        Position(string=6, fret=24),
    ]


def test_has_no_place_for_a_note_below_the_lowest_string() -> None:
    assert STANDARD.positions(Pitch.from_name("D2")) == []
    assert DROP_D.positions(Pitch.from_name("D2")) == [Position(string=6, fret=0)]


def test_has_no_place_for_a_note_above_the_last_fret() -> None:
    assert STANDARD.positions(Pitch.from_name("F6")) == []


def test_gives_the_pitch_at_a_position() -> None:
    assert STANDARD.pitch_at(Position(string=5, fret=3)) == Pitch.from_name("C3")


def test_reads_a_custom_tuning_from_the_lowest_string() -> None:
    tuning = Tuning.from_names("C2", "G2", "D3", "G3", "B3", "D4")

    assert tuning.positions(Pitch.from_name("C2")) == [Position(string=6, fret=0)]


def test_rejects_a_tuning_without_strings() -> None:
    with pytest.raises(ValueError, match="at least one string"):
        Tuning.from_names()
