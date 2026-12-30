import numpy as np
import pytest

from amanuensis.guitars.missing_bass import missing_bass
from tests.strums import RATE, SECONDS, placed, strums

SECTIONS = 6


def song(playing: set[int], quieter: float = 0.0) -> np.ndarray:
    parts = [placed(strums(seed), 0.0) for seed in range(SECTIONS)]
    return np.concatenate(
        [part if index in playing else quieter * part for index, part in enumerate(parts)]
    )


def section(signal: np.ndarray, index: int) -> np.ndarray:
    length = int(SECONDS * RATE)
    return signal[index * length : (index + 1) * length]


GUITARS = song(set(range(SECTIONS)))


def test_a_third_sound_is_the_bass_when_the_bass_goes_missing() -> None:
    third, bass = song({2, 3}), song({0, 1, 4, 5}, quieter=0.1)

    assert np.array_equal(missing_bass(third, bass, GUITARS, RATE, SECONDS), third)


def test_a_third_sound_beside_the_bass_is_a_guitar() -> None:
    third, bass = song({2, 3}), song({0, 1, 2, 3, 4, 5})

    assert not missing_bass(third, bass, GUITARS, RATE, SECONDS).any()


def test_one_section_without_bass_is_enough_for_the_whole_stretch() -> None:
    third, bass = song({2, 3}), song({0, 1, 3, 4, 5}, quieter=0.1)

    assert np.array_equal(missing_bass(third, bass, GUITARS, RATE, SECONDS), third)


def test_every_stretch_is_judged_by_itself() -> None:
    third, bass = song({1, 4}), song({0, 2, 3, 4, 5}, quieter=0.1)

    found = missing_bass(third, bass, GUITARS, RATE, SECONDS)

    assert np.array_equal(section(found, 1), section(third, 1))
    assert not section(found, 4).any()


@pytest.mark.parametrize("third", [song(set()), song({2, 3})])
def test_a_song_without_bass_misses_none(third: np.ndarray) -> None:
    assert not missing_bass(third, song(set()), GUITARS, RATE, SECONDS).any()


def test_a_song_that_gets_quiet_does_not_miss_its_bass() -> None:
    quiet = song({0, 1, 2, 3}, quieter=0.05)

    assert not missing_bass(song({4, 5}), quiet, quiet, RATE, SECONDS).any()


@pytest.mark.parametrize("silent", [{0, 1}, {4, 5}])
def test_a_bass_that_starts_late_or_stops_early_is_not_missing(silent: set[int]) -> None:
    bass = song(set(range(SECTIONS)) - silent)

    assert not missing_bass(song(silent), bass, GUITARS, RATE, SECONDS).any()
