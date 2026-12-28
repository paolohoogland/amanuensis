import numpy as np
import pytest
from bench_sections import SONGS, Moment, leak, play, split_at_the_right_places
from bench_split_songs import RATE, Place

from tests.strums import level, strums

ALONE_THEN_BOTH = (
    Moment(2.0, (Place(-0.4), None)),
    Moment(2.0, (Place(-0.4), Place(0.5))),
)


def recordings() -> tuple[np.ndarray, np.ndarray]:
    return strums(1).astype(float), strums(2).astype(float)


def seconds(signal: np.ndarray, start: float, end: float) -> np.ndarray:
    return signal[int(start * RATE) : int(end * RATE)]


def test_a_guitar_is_silent_until_it_joins() -> None:
    first, second = play(ALONE_THEN_BOTH, recordings(), seed=0)

    assert not seconds(second, 0, 2).any()
    assert level(seconds(second, 2, 4)) > -60
    assert level(seconds(first, 0, 2)) > -60


def test_a_guitar_moves_to_its_next_place() -> None:
    moves = (Moment(2.0, (Place(-0.8), None)), Moment(2.0, (Place(0.8), None)))

    guitar, _ = play(moves, recordings(), seed=0)

    left, right = guitar.T
    assert level(seconds(left, 0, 2)) > level(seconds(right, 0, 2)) + 10
    assert level(seconds(right, 2.5, 4)) > level(seconds(left, 2.5, 4)) + 10


def test_a_perfect_split_has_no_leak() -> None:
    guitar = np.outer(strums(1), [1, 1])

    assert leak(2 * guitar, guitar, guitar) < -80


def test_a_guitar_that_ends_up_in_the_other_one_leaks_completely() -> None:
    guitar = np.outer(strums(1), [1, 1])

    assert leak(guitar, np.zeros_like(guitar), guitar) == pytest.approx(0, abs=0.01)


def test_the_right_places_give_a_lone_guitar_everything() -> None:
    first, second = play(ALONE_THEN_BOTH, recordings(), seed=0)

    part, rest = split_at_the_right_places(first + second, ALONE_THEN_BOTH)

    assert np.array_equal(seconds(part, 0, 2), seconds(first, 0, 2).astype(np.float32))
    assert not seconds(rest, 0, 2).any()
    assert seconds(rest, 2, 4).any()


@pytest.mark.parametrize("name", SONGS)
def test_every_song_lasts_equally_long(name: str) -> None:
    assert sum(moment.seconds for moment in SONGS[name]) == 100
