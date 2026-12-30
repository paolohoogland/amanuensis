import numpy as np
from scipy.signal import butter, sosfilt

from amanuensis.guitars.likeness import (
    attack_likeness,
    attacks,
    attacks_are_alike,
    both_cover_all_pitches,
    pitch_bands,
)
from tests.strums import RATE, placed, strums


def bands(sound: np.ndarray) -> np.ndarray:
    return pitch_bands(placed(sound, 0.0), RATE)


def test_an_echo_has_the_same_attacks() -> None:
    guitar = strums(1)
    echo = np.roll(guitar, int(0.3 * RATE))

    assert attacks_are_alike(bands(guitar), bands(echo), RATE)


def test_two_guitars_have_their_own_attacks() -> None:
    assert not attacks_are_alike(bands(strums(1)), bands(strums(2)), RATE)


def test_a_sound_is_most_like_itself() -> None:
    own, other = attacks(bands(strums(1))), attacks(bands(strums(2)))

    assert attack_likeness(own, own, RATE) > 0.99
    assert attack_likeness(own, other, RATE) < 0.2


def test_two_guitars_cover_all_pitches() -> None:
    assert both_cover_all_pitches(bands(strums(1)), bands(strums(2)))


def test_a_sound_in_the_middle_pitches_does_not_cover_them_all() -> None:
    middle = sosfilt(butter(4, [250, 1000], "bandpass", fs=RATE, output="sos"), strums(2))

    assert not both_cover_all_pitches(bands(strums(1)), bands(middle))
