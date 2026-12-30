import numpy as np
import pytest

from amanuensis.guitars.sections import choose, unmix_sections
from amanuensis.guitars.unmix import unmix_guitars
from tests.strums import RATE, SECONDS, level, melody, placed, strums

SONG = (-0.4, 0.6)


def both(seed: int, low: float = SONG[0], high: float = SONG[1]) -> np.ndarray:
    return placed(strums(seed), low) + placed(strums(seed + 50), high)


def wide(seed: int) -> np.ndarray:
    dry = strums(seed)
    return placed(dry, -0.3) + placed(0.5 * np.roll(dry, int(0.02 * RATE)), -1.0)


def test_guitars_that_stay_keep_the_places_of_the_song() -> None:
    assert choose(both(1), RATE, SONG) == SONG


def test_guitars_that_move_are_followed() -> None:
    assert choose(both(1, -0.9, 0.2), RATE, SONG) == pytest.approx((-0.9, 0.2), abs=0.06)


def test_a_lone_guitar_with_a_wide_echo_is_one_guitar() -> None:
    assert choose(wide(1), RATE, SONG) == 0


def test_a_quiet_second_guitar_is_not_given_away() -> None:
    quiet = 10 ** (-15 / 20) * strums(1)

    assert choose(placed(quiet, SONG[0]) + placed(strums(51), SONG[1]), RATE, SONG) == SONG


def test_silence_keeps_the_places_of_the_song() -> None:
    assert choose(np.zeros((RATE, 2), dtype=np.float32), RATE, SONG) == SONG


def test_a_song_where_nothing_changes_sounds_the_same_as_before() -> None:
    song = np.concatenate(
        [placed(melody(seed), SONG[0]) + placed(melody(seed + 50), SONG[1]) for seed in range(4)]
    )

    before, after = unmix_guitars(song, RATE, SONG), unmix_sections(song, RATE, SONG, SECONDS)

    assert all(np.array_equal(one, other) for one, other in zip(before, after, strict=True))


def test_no_sound_is_lost_where_the_choice_changes() -> None:
    song = np.concatenate([wide(1), both(2), both(3, -0.9, 0.2), both(4)])

    guitars = unmix_sections(song, RATE, SONG, SECONDS)

    assert level(np.sum(guitars, axis=0) - song) < level(song) - 60


def test_a_lone_guitar_gets_its_whole_section() -> None:
    song = np.concatenate([wide(1), both(2)])

    second = unmix_sections(song, RATE, SONG, SECONDS)[1]

    alone = slice(0, int((SECONDS - 1) * RATE))
    assert level(second[alone]) < level(song[alone]) - 60


def test_a_guitar_on_both_sides_is_one_guitar() -> None:
    twice = placed(melody(2), -1.0) + placed(melody(2, shift=0.02), 1.0)
    other = placed(melody(32), 0.3)

    guitars = unmix_sections(twice + other, RATE, SONG, SECONDS)

    assert len(guitars) == 2
    assert level(guitars[0] - twice) < level(twice) - 4
    assert level(guitars[1] - other) < level(other) - 4


def test_a_third_sound_in_the_middle_gets_its_own_part() -> None:
    pairs = [placed(melody(seed), -0.9) + placed(melody(seed + 50), 0.9) for seed in range(4)]
    middle = [placed(melody(seed + 80), 0.0) for seed in range(2)]
    song = np.concatenate([*pairs[:2], pairs[2] + middle[0], pairs[3] + middle[1]])

    guitars = unmix_sections(song, RATE, (-0.9, 0.9), SECONDS)

    assert len(guitars) == 3
    before, during = slice(0, int(1.8 * SECONDS * RATE)), slice(int(2 * SECONDS * RATE), None)
    expected = np.concatenate(middle)
    assert not guitars[2][before].any()
    assert level(guitars[2][during] - expected) < level(expected) - 4
    assert level(np.sum(guitars, axis=0) - song) < level(song) - 60
