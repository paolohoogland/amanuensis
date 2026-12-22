import pytest

from amanuensis.bar_grid import DEFAULT_TEMPO, bar_grid
from amanuensis.domain.beats import Beats


def steady(bpm: float, count: int, start: float = 0.0) -> tuple[float, ...]:
    return tuple(start + index * 60 / bpm for index in range(count))


def test_bars_start_on_the_detected_downbeats_in_four_four() -> None:
    times = steady(120, 16)
    grid = bar_grid(Beats(times, times[::4], duration=8.0))

    assert grid.beats_per_bar == 4
    assert grid.bar_starts == pytest.approx(times[:13:4])


def test_three_four_wins_when_downbeats_are_missed_or_spurious() -> None:
    times = steady(150, 31)
    downbeats = (times[0], times[3], times[9], times[10], times[12], times[18], times[24])
    grid = bar_grid(Beats(times, downbeats, duration=times[-1]))

    assert grid.beats_per_bar == 3
    assert grid.bar_starts == pytest.approx(times[:30:3])


def test_bars_follow_where_most_downbeats_fall() -> None:
    times = steady(120, 17, start=0.5)
    downbeats = (times[1], times[5], times[9], times[14])
    grid = bar_grid(Beats(times, downbeats, duration=times[-1]))

    assert grid.bar_starts[1:4] == pytest.approx((times[1], times[5], times[9]))


def test_the_first_bar_starts_at_or_before_the_song() -> None:
    times = steady(120, 16, start=0.7)
    grid = bar_grid(Beats(times, times[1::4], duration=times[-1]))

    assert grid.bar_starts[0] <= 0 < grid.bar_starts[1]
    assert grid.bar_starts[1] == pytest.approx(times[1])


def test_the_last_bar_ends_at_or_after_the_song() -> None:
    times = steady(120, 9)
    grid = bar_grid(Beats(times, times[::4], duration=6.1))

    assert grid.end >= 6.1
    assert grid.end - grid.bar_starts[-1] == pytest.approx(2.0)


def test_missing_beats_are_filled_in() -> None:
    times = steady(120, 16)
    gappy = times[:5] + times[8:]
    grid = bar_grid(Beats(gappy, times[::4], duration=times[-1]))

    assert grid.beats[:16] == pytest.approx(times)


def test_tempo_is_the_typical_beat_rate() -> None:
    times = steady(96, 24)
    grid = bar_grid(Beats(times, times[::4], duration=times[-1]))

    assert grid.tempo == pytest.approx(96)


def test_a_song_without_beats_gets_a_default_grid() -> None:
    grid = bar_grid(Beats((), (), duration=5.0))

    assert grid.beats_per_bar == 4
    assert grid.tempo == pytest.approx(DEFAULT_TEMPO)
    assert grid.bar_starts[0] == 0
    assert grid.end >= 5.0
