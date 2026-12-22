from collections import Counter
from dataclasses import dataclass
from itertools import pairwise
from statistics import median

from amanuensis.domain.beats import Beats

DEFAULT_TEMPO = 120.0
METERS = (4, 3)


@dataclass(frozen=True)
class BarGrid:
    beats: tuple[float, ...]
    beats_per_bar: int

    @property
    def bar_starts(self) -> tuple[float, ...]:
        return self.beats[: -1 : self.beats_per_bar]

    @property
    def end(self) -> float:
        return self.beats[-1]

    @property
    def tempo(self) -> float:
        return 60 / _step(self.beats)


def bar_grid(beats: Beats) -> BarGrid:
    times = _filled(beats.times) if len(beats.times) > 1 else (0.0, 60 / DEFAULT_TEMPO)
    meter = max(METERS, key=lambda candidate: _votes(times, beats.downbeats, candidate))
    phase = _phase(times, beats.downbeats, meter)
    return BarGrid(_covering(times, phase, meter, beats.duration), meter)


def _step(times: tuple[float, ...]) -> float:
    return median(later - earlier for earlier, later in pairwise(times))


def _filled(times: tuple[float, ...]) -> tuple[float, ...]:
    step = _step(times)
    filled = [times[0]]
    for earlier, later in pairwise(times):
        parts = max(round((later - earlier) / step), 1)
        filled.extend(earlier + (later - earlier) * k / parts for k in range(1, parts))
        filled.append(later)
    return tuple(filled)


def _nearest(times: tuple[float, ...], time: float) -> int:
    return min(range(len(times)), key=lambda index: abs(times[index] - time))


def _votes(times: tuple[float, ...], downbeats: tuple[float, ...], meter: int) -> int:
    lengths = [
        _nearest(times, later) - _nearest(times, earlier) for earlier, later in pairwise(downbeats)
    ]
    return sum(length // meter for length in lengths if length > 0 and length % meter == 0)


def _phase(times: tuple[float, ...], downbeats: tuple[float, ...], meter: int) -> int:
    phases = Counter(_nearest(times, downbeat) % meter for downbeat in downbeats)
    return phases.most_common(1)[0][0] if phases else 0


def _covering(
    times: tuple[float, ...], phase: int, meter: int, duration: float
) -> tuple[float, ...]:
    step = _step(times)
    beats = list(times)
    while beats[0] > 0 or phase % meter:
        beats.insert(0, beats[0] - step)
        phase += 1
    while beats[-1] < duration or (len(beats) - 1) % meter:
        beats.append(beats[-1] + step)
    return tuple(beats)
