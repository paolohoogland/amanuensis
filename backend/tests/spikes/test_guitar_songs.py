import numpy as np
import pytest
from bench_split_songs import RATE, Place
from guitar_songs import TONES, Moment, play, split_at_the_right_places

from tests.strums import level, strums

LEFT, MIDDLE, RIGHT = Place(-0.8), Place(0.0), Place(0.8)
ALONE_THEN_BOTH = (
    Moment(2.0, ((LEFT,), ())),
    Moment(2.0, ((LEFT,), (RIGHT,))),
)


def takes(*seeds: int) -> list[np.ndarray]:
    return [strums(seed).astype(float) for seed in seeds]


def seconds(signal: np.ndarray, start: float, end: float) -> np.ndarray:
    return signal[int(start * RATE) : int(end * RATE)]


def test_a_guitar_is_silent_until_it_joins() -> None:
    first, second = play(ALONE_THEN_BOTH, [takes(1), takes(2)], seed=0)

    assert not seconds(second, 0, 2).any()
    assert level(seconds(second, 2, 4)) > -60
    assert level(seconds(first, 0, 2)) > -60


def test_a_guitar_moves_to_its_next_place() -> None:
    moves = (Moment(2.0, ((LEFT,),)), Moment(2.0, ((RIGHT,),)))

    (guitar,) = play(moves, [takes(1)], seed=0)

    left, right = guitar.T
    assert level(seconds(left, 0, 2)) > level(seconds(right, 0, 2)) + 10
    assert level(seconds(right, 2.5, 4)) > level(seconds(left, 2.5, 4)) + 10


def test_a_guitar_recorded_twice_plays_on_both_sides() -> None:
    song = (Moment(4.0, ((Place(-1.0), Place(1.0)),)),)

    (guitar,) = play(song, [takes(1, 2)], seed=0)

    left, right = guitar.T
    assert level(left) == pytest.approx(level(right), abs=3)
    assert abs(np.corrcoef(left, right)[0, 1]) < 0.9


def test_an_echo_comes_back_on_the_other_side() -> None:
    click = np.zeros(2 * RATE)
    click[100] = 1.0

    (guitar,) = play((Moment(2.0, ((Place(-0.8, "echo"),),)),), [[click]], seed=0)

    left, right = np.abs(seconds(guitar, 0.3, 0.4)).max(axis=0)
    assert right > 5 * left


def test_the_right_places_give_a_lone_guitar_everything() -> None:
    first, second = play(ALONE_THEN_BOTH, [takes(1), takes(2)], seed=0)

    part, rest = split_at_the_right_places(first + second, ALONE_THEN_BOTH)

    assert np.array_equal(seconds(part, 0, 2), seconds(first, 0, 2).astype(np.float32))
    assert not seconds(rest, 0, 2).any()
    assert seconds(rest, 2, 4).any()


def test_the_right_places_keep_both_sides_together() -> None:
    song = (Moment(4.0, ((LEFT, RIGHT), (MIDDLE,))),)
    sides, middle = play(song, [takes(1, 2), takes(3)], seed=0)

    parts = split_at_the_right_places(sides + middle, song)

    assert len(parts) == 2
    assert level(parts[0] - sides) < level(sides) - 5
    assert level(parts[1] - middle) < level(middle) - 5


@pytest.mark.parametrize("tone", TONES)
def test_a_tone_changes_the_sound_but_not_the_loudness(tone: str) -> None:
    sound = strums(1).astype(float)

    changed = TONES[tone](sound)

    assert level(changed) == pytest.approx(level(sound), abs=0.1)
    assert (tone == "clean") == np.array_equal(changed, sound)
