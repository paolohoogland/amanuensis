from itertools import pairwise

import numpy as np
import pytest

from amanuensis.bars.grid import DEFAULT_TEMPO, BarGrid, bar_grid
from amanuensis.domain.beat_scores import BeatScores
from tests.pulse import RATE, scores, song, steady

CLOSE = 0.021


@pytest.mark.parametrize("beats", [2, 3, 4, 5, 7])
def test_finds_the_time_signature(beats: int) -> None:
    grid = bar_grid(song([beats] * 12))

    assert grid.bar_lengths[:12] == (beats,) * 12
    assert grid.bar_starts[:12] == pytest.approx(steady(120 / beats, 12), abs=CLOSE)


def test_six_beats_are_two_bars_of_three() -> None:
    assert bar_grid(song([6] * 8)).bar_lengths[:16] == (3,) * 16


def test_follows_a_change_of_time_signature() -> None:
    lengths = [4] * 8 + [3] * 8 + [5] * 6 + [4] * 6

    assert bar_grid(song(lengths)).bar_lengths[: len(lengths)] == tuple(lengths)


def test_writes_a_single_odd_bar() -> None:
    lengths = [4] * 6 + [2] + [4] * 6

    assert bar_grid(song(lengths)).bar_lengths[: len(lengths)] == tuple(lengths)


def test_missed_and_stray_bar_starts_do_not_change_the_time_signature() -> None:
    times = steady(120, 49)
    lines = [time for index, time in enumerate(times[::4]) if index not in (3, 7)]
    grid = bar_grid(scores(times, [*lines, times[21]], duration=times[-1]))

    assert grid.bar_lengths[:12] == (4,) * 12


def test_the_first_bar_starts_at_or_before_the_song() -> None:
    times = steady(120, 34, start=0.7)
    grid = bar_grid(scores(times, times[1::4]))

    assert grid.bar_starts[0] <= 0 < grid.bar_starts[1]
    assert grid.bar_starts[1] == pytest.approx(times[1], abs=CLOSE)


def test_a_late_first_beat_leaves_room_for_the_intro() -> None:
    times = steady(120, 33, start=9.0)
    grid = bar_grid(scores(times, times[::4]))

    assert -2 < grid.bar_starts[0] <= 0
    assert any(start == pytest.approx(9.0, abs=CLOSE) for start in grid.bar_starts)


def test_the_last_bar_ends_at_or_after_the_song() -> None:
    times = steady(120, 34)
    grid = bar_grid(scores(times, times[::4], duration=20.0))

    assert grid.end >= 20.0
    assert grid.end - grid.bar_starts[-1] == pytest.approx(2.0, rel=0.03)


def test_the_bars_use_every_beat() -> None:
    grid = bar_grid(song([4, 4, 3, 4, 4, 2, 4, 4, 4]))

    assert sum(grid.bar_lengths) == len(grid.beats) - 1


def test_each_bar_has_its_own_tempo() -> None:
    grid = BarGrid((0.0, 0.5, 1.0, 1.5, 2.0, 2.25, 2.5, 2.75), (4, 3))

    assert grid.tempos == pytest.approx((120, 240))


def test_a_very_short_song_gets_a_bar() -> None:
    grid = bar_grid(scores([0.1], duration=0.2))

    assert grid.bar_starts[0] <= 0
    assert grid.end >= 0.2


def test_a_song_without_beats_gets_a_default_grid() -> None:
    silence = BeatScores(np.full(250, -8.0), np.full(250, -8.0), np.zeros(250), RATE)

    grid = bar_grid(silence)

    assert set(grid.bar_lengths) == {4}
    assert grid.tempos[0] == pytest.approx(DEFAULT_TEMPO)
    assert grid.bar_starts[0] == 0
    assert grid.end >= 5.0


def test_strong_bar_lines_hold_unsure_beats_in_place() -> None:
    bars = steady(176 / 5, 14)
    beats = steady(176, 70)
    unsure = scores(bars, bars, duration=bars[-1] + 1.7, notes=beats)
    unsure.beat[[round(time * RATE) for time in beats if time not in bars]] = 0.2

    grid = bar_grid(unsure)

    assert set(grid.bar_lengths[:14]) == {5}
    assert grid.tempos[:14] == pytest.approx([176] * 14, rel=0.03)


def test_the_notes_tell_five_quick_beats_from_three_slow_ones() -> None:
    bars = steady(176 / 5, 14)
    eighth = 30 / 176
    notes = [bar + step * eighth for bar in bars for step in (0, 1, 2, 3, 5, 6, 7, 8)]

    grid = bar_grid(scores(bars, bars, duration=bars[-1] + 1.7, notes=notes))

    assert set(grid.bar_lengths[:14]) == {5}


def test_a_short_hesitation_does_not_make_an_odd_bar() -> None:
    before = steady(108, 40)
    after = steady(108, 40, start=before[-1] + 1.5 * 60 / 108)

    grid = bar_grid(scores(before + after, before[::4] + after[::4]))

    assert set(grid.bar_lengths) == {4}


def test_silence_at_the_end_keeps_the_time_signature() -> None:
    times = steady(158, 60)

    grid = bar_grid(scores(times, times[::3], duration=times[-1] + 12))

    assert set(grid.bar_lengths) == {3}
    assert grid.tempos == pytest.approx([158] * len(grid.tempos), rel=0.03)


def test_fills_in_missing_beats() -> None:
    times = steady(120, 32)

    grid = bar_grid(scores(times[:9] + times[12:], times[::4], duration=16.0))

    assert grid.beats[:32] == pytest.approx(times, abs=CLOSE)


def test_ignores_a_moment_at_double_speed() -> None:
    times = steady(100, 32)
    heard = scores(times, times[::4])
    for early, late in pairwise(times[10:14]):
        heard.beat[round((early + late) / 2 * RATE)] = 0.5

    assert bar_grid(heard).beats[:32] == pytest.approx(times, abs=CLOSE)


def test_follows_a_new_tempo() -> None:
    slow = steady(100, 40)
    fast = steady(176, 80, start=slow[-1] + 0.6)

    grid = bar_grid(scores(slow + fast, slow[::4] + fast[::4]))

    assert grid.beats[:120] == pytest.approx(slow + fast, abs=CLOSE)


def test_keeps_the_beats_on_both_sides_of_a_break() -> None:
    before, after = steady(120, 40), steady(120, 40, start=26.0)

    grid = bar_grid(scores(before + after, before[::4] + after[::4]))

    assert grid.beats[:40] == pytest.approx(before, abs=CLOSE)
    assert all(min(abs(beat - time) for beat in grid.beats) < CLOSE for time in after)


def test_never_beats_faster_than_a_tab_can_be_read() -> None:
    times = steady(220, 80)

    assert max(bar_grid(scores(times, times[::4])).tempos) <= 200


def test_the_time_signature_changes_on_a_clear_bar_start() -> None:
    times = steady(176, 114)
    song = scores(times, [*times[:50:5], *times[65::3]], duration=times[-1])
    for beats, score in (((50,), 2.0), ((53, 56, 59, 62), 1.5), ((55, 60), 0.5)):
        song.bar_start[[round(times[beat] * RATE) for beat in beats]] = score

    assert bar_grid(song).bar_lengths[:29] == (5,) * 13 + (3,) * 16


def test_a_few_closing_notes_do_not_change_the_time_signature() -> None:
    times = steady(176, 69)
    song = scores(times, times[:61:5], duration=times[-1] + 3)
    for beat, score in ((60, 5.0), (64, 2.0), (68, 3.0)):
        song.bar_start[round(times[beat] * RATE)] = score

    assert set(bar_grid(song).bar_lengths) == {5}


def test_a_double_time_passage_keeps_the_speed_of_the_song() -> None:
    times = steady(90, 64)
    times += steady(180, 64, start=times[-1] + 60 / 90)
    times += steady(90, 64, start=times[-1] + 60 / 180)

    grid = bar_grid(scores(times, times[::4]))

    assert set(grid.bar_lengths) == {4}
    assert grid.tempos == pytest.approx([90] * len(grid.tempos), rel=0.04)


def test_double_time_bars_are_joined_at_the_clear_bar_starts() -> None:
    times = steady(90, 66)
    fast = steady(180, 60, start=times[-1] + 60 / 90)
    after = steady(90, 64, start=fast[-1] + 60 / 180)
    lines = [*times[2::4], *fast[::8], *after[::4]]

    grid = bar_grid(scores([*times, *fast, *after], lines))

    missed = [line for line in lines if min(abs(line - start) for start in grid.bar_starts) > 0.05]
    assert missed == []


def test_a_slow_intro_does_not_slow_down_the_song() -> None:
    times = steady(90, 16)
    times += steady(180, 128, start=times[-1] + 60 / 90)

    grid = bar_grid(scores(times, times[::4]))

    assert np.median(grid.tempos) == pytest.approx(180, rel=0.03)
