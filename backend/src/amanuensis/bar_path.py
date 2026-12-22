from dataclasses import dataclass

import numpy as np

from amanuensis.domain.beat_scores import BeatScores

FASTEST_BEAT = 0.3
SLOWEST_BEAT = 1.2
LENGTH_COSTS = {2: 2.0, 3: 0.5, 4: 0.0, 5: 1.0, 7: 1.0}
CHANGE_COST = 10.0
DOUBT_COST = 2.0
OCTAVE_COST = 60.0
TEMPO_STEP = 0.02
BEAT_LIMITS = (-1.0, 6.0)
BAR_LIMITS = (-5.0, 8.0)
BAR_BONUS = 1.0
NOTE_WEIGHT = 0.7
NOTE_LIMIT = 4.0
NOTE_SURROUNDINGS = 2.0
LATE_COST = 0.5
UNREACHED = -1e9


@dataclass(frozen=True)
class BarSpan:
    start: float
    seconds: float
    beats: int

    @property
    def tempo(self) -> float:
        return 60 * self.beats / self.seconds


@dataclass(frozen=True, eq=False)
class _Evidence:
    bar_line: np.ndarray
    beat: np.ndarray
    off_beat: np.ndarray
    change_cost: np.ndarray


class _Shapes:
    def __init__(self, rate: float) -> None:
        fastest, slowest = round(FASTEST_BEAT * rate), round(SLOWEST_BEAT * rate)
        self.kind, self.beats, self.frames = np.array(
            [
                (kind, beats, frames)
                for kind, beats in enumerate(LENGTH_COSTS)
                for frames in range(beats * fastest, beats * slowest + 1)
            ]
        ).T
        octaves = np.log2(self.frames / self.beats / fastest)
        self.tempo = np.round(octaves / TEMPO_STEP).astype(int)
        self.size = (len(LENGTH_COSTS), int(self.tempo.max()) + 1)
        self.group = self.kind * self.size[1] + self.tempo
        self.groups, self.firsts = np.unique(self.group, return_index=True)
        steps = np.abs(np.subtract.outer(np.arange(self.size[1]), np.arange(self.size[1])))
        self.tempo_costs = np.where(steps <= 1, 0.0, OCTAVE_COST * TEMPO_STEP * steps)
        self.new_length = 1 - np.eye(self.size[0])

    def costs_before(self, shape: int, change_cost: float) -> np.ndarray:
        tempo = self.tempo_costs[self.tempo, self.tempo[shape]]
        return np.asarray(tempo + change_cost * self.new_length[self.kind, self.kind[shape]])


def bar_spans(scores: BeatScores) -> list[BarSpan]:
    heard = np.flatnonzero(scores.beat > 0)
    if len(heard) < 2:
        return []
    shapes = _Shapes(scores.rate)
    margin = int(shapes.frames.max())
    evidence = _evidence(scores, slice(heard[0], heard[-1] + 1), margin)
    gains = _gains(evidence, shapes)
    totals = _totals(gains, evidence, shapes, margin)
    return [
        BarSpan(
            float(end - shapes.frames[shape] - margin) / scores.rate,
            float(shapes.frames[shape]) / scores.rate,
            int(shapes.beats[shape]),
        )
        for end, shape in _best_bars(gains, totals, evidence, shapes, margin)
    ]


def _evidence(scores: BeatScores, heard: slice, margin: int) -> _Evidence:
    def track(values: np.ndarray, part: slice) -> np.ndarray:
        padded = np.zeros(len(values) + 2 * margin)
        padded[margin : margin + len(values)][part] = values[part]
        return padded

    note = track(_note_gains(scores), slice(None))
    beat = note + track(np.clip(_nearby(scores.beat, 1), *BEAT_LIMITS), heard)
    bar_start = np.clip(_nearby(scores.bar_start, 2), *BAR_LIMITS)
    doubt = track(BAR_LIMITS[1] - bar_start, heard)
    return _Evidence(
        bar_line=beat + track(bar_start + BAR_BONUS, heard),
        beat=beat,
        off_beat=note,
        change_cost=CHANGE_COST + DOUBT_COST * doubt,
    )


def _gains(evidence: _Evidence, shapes: _Shapes) -> np.ndarray:
    size = len(evidence.bar_line)
    gains = np.empty((len(shapes.frames), size), np.float32)
    for gain, beats, frames in zip(gains, shapes.beats, shapes.frames, strict=True):
        gain[:] = evidence.bar_line - LENGTH_COSTS[beats]
        for half_beat in range(1, 2 * beats):
            back = round(frames * half_beat / (2 * beats))
            gain[back:] += (evidence.off_beat if half_beat % 2 else evidence.beat)[: size - back]
    return gains.T


def _note_gains(scores: BeatScores) -> np.ndarray:
    around = round(NOTE_SURROUNDINGS * scores.rate)
    level = scores.onset / (_local_mean(scores.onset, around) + 1e-3)
    attack = _nearby(np.minimum(level, NOTE_LIMIT), 1)
    return np.asarray(NOTE_WEIGHT * (attack - _local_mean(attack, around)))


def _nearby(values: np.ndarray, reach: int) -> np.ndarray:
    late = LATE_COST * np.abs(np.arange(-reach, reach + 1))
    padded = np.pad(values, reach, mode="edge")
    nearby = np.lib.stride_tricks.sliding_window_view(padded, 2 * reach + 1) - late
    return np.asarray(nearby.max(axis=1))


def _local_mean(values: np.ndarray, reach: int) -> np.ndarray:
    window = np.full(2 * reach + 1, 1 / (2 * reach + 1))
    return np.convolve(np.pad(values, reach, mode="edge"), window, "valid")


def _totals(gains: np.ndarray, evidence: _Evidence, shapes: _Shapes, margin: int) -> np.ndarray:
    totals = np.full((len(gains), *shapes.size), UNREACHED, np.float32)
    totals[:margin] = 0
    totals[margin] = evidence.bar_line[margin]
    shortest = int(shapes.frames.min())
    for first in range(margin + 1, len(gains), shortest):
        ends = np.arange(first, min(first + shortest, len(gains)))
        best = np.full((len(ends), shapes.size[0] * shapes.size[1]), UNREACHED)
        arrivals = _arrivals(gains, totals, shapes, ends)
        best[:, shapes.groups] = np.maximum.reduceat(arrivals, shapes.firsts, axis=1)
        same_length = (best.reshape(-1, *shapes.size, 1) - shapes.tempo_costs).max(axis=2)
        change_costs = evidence.change_cost[ends, None, None, None] * shapes.new_length[..., None]
        totals[ends] = (same_length[:, :, None] - change_costs).max(axis=1)
    return totals


def _arrivals(
    gains: np.ndarray, totals: np.ndarray, shapes: _Shapes, ends: np.ndarray
) -> np.ndarray:
    before = totals[ends[:, None] - shapes.frames, shapes.kind, shapes.tempo]
    return np.asarray(before + gains[ends])


def _best_bars(
    gains: np.ndarray, totals: np.ndarray, evidence: _Evidence, shapes: _Shapes, margin: int
) -> list[tuple[int, int]]:
    ends = np.arange(len(gains) - margin, len(gains))
    last, shape = divmod(int(_arrivals(gains, totals, shapes, ends).argmax()), len(shapes.frames))
    bars = [(int(ends[last]), shape)]
    while (start := bars[-1][0] - int(shapes.frames[bars[-1][1]])) > margin:
        arrivals = _arrivals(gains, totals, shapes, np.array([start]))[0]
        costs = shapes.costs_before(bars[-1][1], float(evidence.change_cost[start]))
        bars.append((start, int((arrivals - costs).argmax())))
    return bars[::-1]
