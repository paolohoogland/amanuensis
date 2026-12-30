import numpy as np

from amanuensis.bars.double_time import without_double_time
from amanuensis.bars.path import BarSpan
from amanuensis.domain.beat_scores import BeatScores

SLOW = [BarSpan(index * 2.0, 2.0, 4) for index in range(10)]


def fast(count: int, beats: int = 4) -> list[BarSpan]:
    return [BarSpan(20.0 + index * beats / 4, beats / 4, beats) for index in range(count)]


def heard(clear: list[float]) -> BeatScores:
    bar_start = np.full(2000, -8.0)
    bar_start[[round(time * 50) for time in clear]] = 8.0
    return BeatScores(np.zeros(2000), bar_start, np.zeros(2000), 50)


def test_two_double_time_bars_become_one() -> None:
    spans = without_double_time(SLOW + fast(4), heard([20.0, 22.0]))

    assert spans[10:] == [BarSpan(20.0, 2.0, 4), BarSpan(22.0, 2.0, 4)]


def test_an_odd_bar_out_becomes_a_half_bar() -> None:
    spans = without_double_time(SLOW + fast(5), heard([21.0, 23.0]))

    assert spans[10:] == [BarSpan(20.0, 1.0, 2), BarSpan(21.0, 2.0, 4), BarSpan(23.0, 2.0, 4)]


def test_every_moment_stays_in_a_bar() -> None:
    for beats in (3, 4, 5):
        for count in (1, 2, 5):
            spans = SLOW + fast(count, beats)
            joined = without_double_time(spans, heard([20.0]))
            assert sum(span.seconds for span in joined) == sum(span.seconds for span in spans)


def test_a_song_without_slow_bars_keeps_its_speed() -> None:
    assert without_double_time(fast(8), heard([20.0])) == fast(8)
