import numpy as np
import pytest
from scipy.signal import butter, sosfilt

from amanuensis.guitars.places import find_guitars
from tests.strums import RATE, SECONDS, placed, strums


@pytest.mark.parametrize(("low", "high"), [(-0.4, 0.5), (-0.8, 0.8), (0.0, 0.6)])
def test_finds_where_two_guitars_sit(low: float, high: float) -> None:
    guitars = find_guitars(placed(strums(1), low) + placed(strums(2), high), RATE)

    assert guitars == pytest.approx((low, high), abs=0.06)


@pytest.mark.parametrize("pan", [-0.6, 0.0, 0.3])
def test_one_guitar_in_one_place_is_one_guitar(pan: float) -> None:
    assert find_guitars(placed(strums(1), pan), RATE) is None


def test_one_guitar_with_a_wide_effect_is_one_guitar() -> None:
    dry = strums(1)
    echo = np.roll(dry, int(0.02 * RATE))

    assert find_guitars(placed(dry, -0.6) + placed(echo, 0.6), RATE) is None


def test_a_sound_in_the_middle_pitches_only_is_not_a_guitar() -> None:
    middle = sosfilt(butter(4, [250, 1000], "bandpass", fs=RATE, output="sos"), strums(2))

    assert find_guitars(placed(strums(1), 0.0) + placed(3 * middle, 0.5), RATE) is None


def test_one_guitar_that_moves_is_one_guitar() -> None:
    song = np.concatenate([placed(strums(1), 0.4), placed(strums(2), 0.0)])

    assert find_guitars(song, RATE, section=SECONDS) is None


def test_the_second_guitar_may_join_late() -> None:
    alone = [placed(strums(seed), -0.4) for seed in (1, 2)]
    together = [placed(strums(seed), -0.4) + placed(strums(seed + 10), 0.5) for seed in (3, 4)]

    guitars = find_guitars(np.concatenate([*alone, *together]), RATE, section=SECONDS)

    assert guitars == pytest.approx((-0.4, 0.5), abs=0.06)


def test_a_short_moment_with_two_sounds_is_not_a_second_guitar() -> None:
    alone = [placed(strums(seed), -0.4) for seed in range(4)]
    moment = placed(strums(5), -0.4) + placed(strums(6), 0.5)

    assert find_guitars(np.concatenate([*alone, moment]), RATE, section=SECONDS) is None


def test_guitars_in_nearly_the_same_place_stay_together() -> None:
    assert find_guitars(placed(strums(1), 0.0) + placed(strums(2), 0.2), RATE) is None


def test_silent_sections_do_not_count() -> None:
    silence = np.zeros((int(5 * SECONDS * RATE), 2), dtype=np.float32)
    together = placed(strums(1), -0.4) + placed(strums(2), 0.5)

    assert find_guitars(np.concatenate([silence, together]), RATE, section=SECONDS) is not None


@pytest.mark.parametrize("channels", [1, 2])
def test_silence_has_no_guitars(channels: int) -> None:
    assert find_guitars(np.zeros((RATE, channels), dtype=np.float32), RATE) is None


def test_mono_cannot_be_told_apart() -> None:
    assert find_guitars(strums(1).reshape(-1, 1), RATE) is None
