import numpy as np
import pytest

from amanuensis.guitars.third_sound import Heard, Third, listen, third_sounds
from tests.strums import RATE, melody, placed

THREE = (-0.8, 0.0, 0.9)
PLAIN = Heard(THREE, clear=False, same_sides=False)
CLEAR = Heard(THREE, clear=True, same_sides=False)
SIDES = Heard(THREE, clear=False, same_sides=True)


def test_hears_a_third_sound_between_two_guitars() -> None:
    song = np.sum([placed(melody(seed), place) for seed, place in enumerate(THREE)], axis=0)

    heard = listen(song, RATE)

    assert heard is not None and heard.clear
    assert heard.places == pytest.approx(THREE, abs=0.1)


def test_two_guitars_have_no_third_sound() -> None:
    heard = listen(placed(melody(1), -0.4) + placed(melody(2), 0.5), RATE)

    assert heard is not None and not heard.clear


def test_the_same_part_on_both_sides_is_heard() -> None:
    twice = placed(melody(2), -1.0) + placed(melody(2, shift=0.02), 1.0)

    heard = listen(twice + placed(melody(32), 0.3), RATE)

    assert heard is not None and heard.same_sides
    assert heard.places == pytest.approx((-1.0, 0.3, 1.0), abs=0.1)


def test_different_parts_on_both_sides_are_different_guitars() -> None:
    song = placed(melody(2), -1.0) + placed(melody(62), 1.0) + placed(melody(32), 0.3)

    heard = listen(song, RATE)

    assert heard is not None and not heard.same_sides


def test_a_wide_echo_is_not_a_guitar_on_both_sides() -> None:
    song = placed(melody(1), 0.0)
    for side, shift in ((-1.0, 0.02), (1.0, 0.03)):
        song = song + placed(0.4 * melody(1, shift), side)

    heard = listen(song, RATE)

    assert heard is not None and not heard.same_sides


def test_silence_is_not_heard() -> None:
    assert listen(np.zeros((RATE, 2), dtype=np.float32), RATE) is None


def test_a_third_sound_has_to_last() -> None:
    third = Third(THREE, same_sides=False)

    assert third_sounds([PLAIN, CLEAR, PLAIN, PLAIN]) == [None] * 4
    assert third_sounds([PLAIN, CLEAR, CLEAR, PLAIN]) == [None, third, third, None]
    assert third_sounds([CLEAR, PLAIN, CLEAR, PLAIN]) == [third, third, third, None]


def test_silence_ends_a_third_sound() -> None:
    assert third_sounds([CLEAR, None, CLEAR]) == [None] * 3


def test_one_section_with_the_same_sides_decides_for_its_neighbours() -> None:
    sides = Third(THREE, same_sides=True)

    assert third_sounds([PLAIN, CLEAR, SIDES, CLEAR]) == [None, sides, sides, sides]
