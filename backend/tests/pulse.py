from collections.abc import Iterable
from itertools import accumulate

import numpy as np

from amanuensis.domain.beat_scores import BeatScores

RATE = 50.0


def scores(
    beats: Iterable[float],
    bar_starts: Iterable[float] = (),
    duration: float = 0.0,
    notes: Iterable[float] | None = None,
) -> BeatScores:
    beats, bar_starts = list(beats), list(bar_starts)
    notes = beats if notes is None else list(notes)
    size = max([round(duration * RATE), *(round(time * RATE) + 1 for time in [*beats, *notes])])
    beat, bar, onset = np.full(size, -8.0), np.full(size, -8.0), np.full(size, 0.1)
    for time in beats:
        beat[round(time * RATE)], bar[round(time * RATE)] = 4.0, -3.0
    for time in bar_starts:
        bar[round(time * RATE)] = 8.0
    for time in notes:
        onset[round(time * RATE)] = 1.0
    return BeatScores(beat, bar, onset, RATE)


def steady(bpm: float, count: int, start: float = 0.0) -> list[float]:
    return [start + index * 60 / bpm for index in range(count)]


def song(lengths: list[int], bpm: float = 120, start: float = 0.0) -> BeatScores:
    times = steady(bpm, sum(lengths), start)
    lines = [times[index] for index in accumulate(lengths[:-1], initial=0)]
    return scores(times, lines, duration=start + sum(lengths) * 60 / bpm)
