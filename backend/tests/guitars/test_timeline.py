import numpy as np
import pytest

from amanuensis.guitars.timeline import is_silent, sections
from tests.strums import RATE, SECONDS, placed, strums


@pytest.mark.parametrize(("seconds", "count"), [(SECONDS / 4, 4), (SECONDS / 3.4, 3)])
def test_sections_are_as_close_to_the_wanted_length_as_possible(seconds: float, count: int) -> None:
    song = placed(strums(1), 0.0)

    parts = sections(song, RATE, seconds)

    assert len(parts) == count
    assert np.array_equal(np.concatenate(parts), song)


def test_a_short_song_is_one_section() -> None:
    assert len(sections(placed(strums(1), 0.0), RATE, 10 * SECONDS)) == 1


def test_tells_silence_from_a_guitar() -> None:
    guitar = placed(strums(1), 0.0)

    assert is_silent(np.zeros_like(guitar))
    assert not is_silent(guitar)
