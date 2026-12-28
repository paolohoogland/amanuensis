import numpy as np
import pytest
from split_three import find_three, steady, unmix_three

from tests.strums import RATE, SECONDS, level, melody, placed, strums

THREE = (-0.8, 0.0, 0.9)
ALL = (True, True, True)
MIDDLE = (False, True, False)


def together(seed: int, places: tuple[float, ...] = THREE) -> np.ndarray:
    return np.sum(
        [placed(strums(seed + 20 * index), place) for index, place in enumerate(places)], axis=0
    )


def wide(seed: int) -> np.ndarray:
    sides = [placed(0.4 * melody(seed, shift), side) for side, shift in ((-1.0, 0.02), (1.0, 0.03))]
    return np.sum([placed(melody(seed), 0.0), *sides], axis=0)


def band(seed: int) -> np.ndarray:
    return np.sum([placed(melody(seed + 20 * n), place) for n, place in enumerate(THREE)], axis=0)


def test_a_guitar_that_skips_one_section_keeps_playing() -> None:
    assert steady([ALL, MIDDLE, ALL]) == [ALL, ALL, ALL]


def test_a_longer_rest_is_a_rest() -> None:
    assert steady([ALL, MIDDLE, MIDDLE, ALL]) == [ALL, MIDDLE, MIDDLE, ALL]


def test_a_guitar_that_joins_late_or_leaves_early_rests() -> None:
    assert steady([MIDDLE, ALL, MIDDLE]) == [MIDDLE, ALL, MIDDLE]


def test_a_lone_guitar_with_a_wide_echo_keeps_all_its_sound() -> None:
    song = np.concatenate([wide(1), wide(2), wide(3), band(4), band(5), band(6)])

    left, _, right = unmix_three(song, RATE, THREE, SECONDS)

    alone, later = slice(0, int(1.5 * SECONDS * RATE)), slice(int(4 * SECONDS * RATE), None)
    assert max(level(left[alone]), level(right[alone])) < level(song[alone]) - 60
    assert min(level(left[later]), level(right[later])) > level(song[later]) - 15


def test_no_sound_is_lost() -> None:
    song = np.concatenate([wide(1), wide(2), together(3), together(4, (-0.8, 0.0)), band(5)])

    parts = unmix_three(song, RATE, THREE, SECONDS)

    assert level(np.sum(parts, axis=0) - song) < level(song) - 60


def test_finds_where_three_guitars_sit() -> None:
    song = np.concatenate([together(seed) for seed in range(3)])

    assert find_three(song, RATE, SECONDS) == pytest.approx(THREE, abs=0.1)


@pytest.mark.parametrize("places", [(0.2,), (-0.4, 0.5), (-0.8, 0.8)])
def test_one_or_two_guitars_are_not_three(places: tuple[float, ...]) -> None:
    song = np.concatenate([together(seed, places) for seed in range(3)])

    assert find_three(song, RATE, SECONDS) is None


def test_a_third_sound_in_one_section_is_not_a_third_guitar() -> None:
    song = np.concatenate([together(0), *(together(seed, (-0.8, 0.9)) for seed in range(1, 4))])

    assert find_three(song, RATE, SECONDS) is None


@pytest.mark.parametrize("channels", [1, 2])
def test_silence_has_no_guitars(channels: int) -> None:
    assert find_three(np.zeros((RATE, channels), dtype=np.float32), RATE, SECONDS) is None
