import pytest

from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch

E2 = Pitch.from_name("E2")


def test_knows_its_duration() -> None:
    assert Note(1.0, 1.5, E2, 0.8).duration == pytest.approx(0.5)


def test_notes_sort_by_start_time() -> None:
    late, early = Note(2.0, 3.0, E2, 0.5), Note(1.0, 4.0, Pitch(60), 0.5)

    assert sorted([late, early]) == [early, late]


@pytest.mark.parametrize(("start", "end"), [(1.0, 1.0), (2.0, 1.0)])
def test_rejects_notes_that_do_not_end_after_they_start(start: float, end: float) -> None:
    with pytest.raises(ValueError, match="end"):
        Note(start, end, E2, 0.5)


def test_rejects_negative_start() -> None:
    with pytest.raises(ValueError, match="start"):
        Note(-0.1, 1.0, E2, 0.5)


@pytest.mark.parametrize("amplitude", [-0.1, 1.1])
def test_rejects_amplitude_outside_zero_to_one(amplitude: float) -> None:
    with pytest.raises(ValueError, match="amplitude"):
        Note(0.0, 1.0, E2, amplitude)
