import numpy as np
import pytest

from amanuensis.guitars.panning import HOP, WINDOW
from amanuensis.guitars.unmix import unmix_guitars
from tests.strums import RATE, level, placed, strums

PLACES = LOW, HIGH = -0.4, 0.5
THREE = (-0.8, 0.0, 0.9)
STEADY = slice(WINDOW, -WINDOW)


FIRST, SECOND = placed(strums(1), LOW), placed(strums(2), HIGH)


def test_loses_no_sound_where_both_guitars_overlap() -> None:
    mix = FIRST + SECOND

    parts = unmix_guitars(mix, RATE, PLACES)

    assert level((sum(parts) - mix)[STEADY]) < level(mix) - 60


def test_gives_each_guitar_its_own_sound() -> None:
    first, second = unmix_guitars(FIRST + SECOND, RATE, PLACES)

    assert level((first - FIRST)[STEADY]) < level(FIRST) - 6
    assert level((second - SECOND)[STEADY]) < level(SECOND) - 6


@pytest.mark.parametrize("quiet", [0, 1])
def test_leaves_a_silent_guitar_silent(quiet: int) -> None:
    alone = [SECOND, FIRST][quiet]

    parts = unmix_guitars(alone, RATE, PLACES)

    assert level(parts[quiet]) < level(alone) - 40


def with_strum_noise(guitar: np.ndarray) -> np.ndarray:
    noise = np.random.default_rng(9).normal(scale=0.3, size=guitar.shape)
    return np.asarray(guitar * (1 + noise), dtype=np.float32)


@pytest.mark.parametrize("resting", [0, 1])
def test_a_resting_guitar_gets_no_leftovers(resting: int) -> None:
    alone = with_strum_noise([SECOND, FIRST][resting])

    parts = unmix_guitars(alone, RATE, PLACES)

    assert level(parts[resting]) < level(alone) - 40
    assert level((sum(parts) - alone)[STEADY]) < level(alone) - 60


def test_a_guitar_is_heard_again_after_its_rest() -> None:
    song = np.concatenate([with_strum_noise(FIRST), FIRST + SECOND])

    _, second = unmix_guitars(song, RATE, PLACES)

    assert level(second[: len(FIRST) - RATE]) < level(FIRST) - 40
    assert level(second[len(FIRST) + RATE :]) > level(SECOND[RATE:]) - 1


def test_a_quiet_guitar_is_not_a_resting_guitar() -> None:
    quiet = 0.3 * SECOND

    _, second = unmix_guitars(FIRST + quiet, RATE, PLACES)

    assert level(second) == pytest.approx(level(quiet), abs=2)


def test_long_songs_have_no_seams_between_blocks() -> None:
    mix = FIRST + SECOND

    whole = unmix_guitars(mix, RATE, PLACES)
    blocks = unmix_guitars(mix, RATE, PLACES, block=24 * HOP)

    for one, other in zip(whole, blocks, strict=True):
        assert level(one - other) < level(mix) - 60


def test_silence_stays_silent() -> None:
    parts = unmix_guitars(np.zeros((RATE, 2), dtype=np.float32), RATE, PLACES)

    assert not np.any(parts)


def test_three_guitars_are_told_apart() -> None:
    guitars = [placed(strums(seed), place) for seed, place in enumerate(THREE)]

    parts = unmix_guitars(np.sum(guitars, axis=0), RATE, THREE)

    for part, guitar in zip(parts, guitars, strict=True):
        assert level(part - guitar) < level(guitar) - 6


@pytest.mark.parametrize("places", [THREE, (-0.9, -0.3, 0.3, 0.9)])
def test_loses_no_sound_with_more_guitars(places: tuple[float, ...]) -> None:
    song = np.sum([placed(strums(seed), place) for seed, place in enumerate(places)], axis=0)

    assert level(np.sum(unmix_guitars(song, RATE, places), axis=0) - song) < level(song) - 60
