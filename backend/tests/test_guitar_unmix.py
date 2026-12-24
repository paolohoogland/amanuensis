import numpy as np
import pytest

from amanuensis.guitar_unmix import unmix_guitars
from amanuensis.panning import HOP, WINDOW, pan_direction

RATE = 44100
LOW, HIGH = -0.4, 0.5
STEADY = slice(WINDOW, -WINDOW)


def strums(seed: int, seconds: float = 2.0) -> np.ndarray:
    noise = np.random.default_rng(seed).standard_normal(int(RATE * seconds))
    time = np.arange(len(noise)) / RATE
    return np.asarray(0.1 * noise * np.exp(-8 * (time % 0.5)), dtype=np.float32)


def placed(signal: np.ndarray, pan: float) -> np.ndarray:
    return np.asarray(signal[:, None] * pan_direction(pan), dtype=np.float32)


def level(signal: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(signal**2) + 1e-20))


FIRST, SECOND = placed(strums(1), LOW), placed(strums(2), HIGH)


def test_loses_no_sound_where_both_guitars_overlap() -> None:
    mix = FIRST + SECOND

    parts = unmix_guitars(mix, RATE, LOW, HIGH)

    assert level((sum(parts) - mix)[STEADY]) < level(mix) - 60


def test_gives_each_guitar_its_own_sound() -> None:
    first, second = unmix_guitars(FIRST + SECOND, RATE, LOW, HIGH)

    assert level((first - FIRST)[STEADY]) < level(FIRST) - 6
    assert level((second - SECOND)[STEADY]) < level(SECOND) - 6


@pytest.mark.parametrize("quiet", [0, 1])
def test_leaves_a_silent_guitar_silent(quiet: int) -> None:
    alone = [SECOND, FIRST][quiet]

    parts = unmix_guitars(alone, RATE, LOW, HIGH)

    assert level(parts[quiet]) < level(alone) - 40


def test_long_songs_have_no_seams_between_blocks() -> None:
    mix = FIRST + SECOND

    whole = unmix_guitars(mix, RATE, LOW, HIGH)
    blocks = unmix_guitars(mix, RATE, LOW, HIGH, block=24 * HOP)

    for one, other in zip(whole, blocks, strict=True):
        assert level(one - other) < level(mix) - 60


def test_silence_stays_silent() -> None:
    parts = unmix_guitars(np.zeros((RATE, 2), dtype=np.float32), RATE, LOW, HIGH)

    assert not np.any(parts)
