import numpy as np
import pytest
from bench_sections import SONGS, leak

from tests.strums import strums


def test_a_perfect_split_has_no_leak() -> None:
    guitar = np.outer(strums(1), [1, 1])

    assert leak(2 * guitar, guitar, guitar) < -80


def test_a_guitar_that_ends_up_in_the_other_one_leaks_completely() -> None:
    guitar = np.outer(strums(1), [1, 1])

    assert leak(guitar, np.zeros_like(guitar), guitar) == pytest.approx(0, abs=0.01)


@pytest.mark.parametrize("name", SONGS)
def test_every_song_lasts_equally_long(name: str) -> None:
    assert sum(moment.seconds for moment in SONGS[name]) == 100
