from dataclasses import dataclass
from itertools import accumulate, pairwise

from amanuensis.bars.double_time import without_double_time
from amanuensis.bars.path import BarSpan, bar_spans
from amanuensis.domain.beat_scores import BeatScores

DEFAULT_TEMPO = 120.0
DEFAULT_LENGTH = 4


@dataclass(frozen=True)
class BarGrid:
    beats: tuple[float, ...]
    bar_lengths: tuple[int, ...]

    @property
    def bar_starts(self) -> tuple[float, ...]:
        return self._lines[:-1]

    @property
    def tempos(self) -> tuple[float, ...]:
        return tuple(
            60 * length / (end - start)
            for length, (start, end) in zip(self.bar_lengths, pairwise(self._lines), strict=True)
        )

    @property
    def end(self) -> float:
        return self.beats[-1]

    @property
    def _lines(self) -> tuple[float, ...]:
        return tuple(self.beats[index] for index in accumulate(self.bar_lengths, initial=0))


def bar_grid(scores: BeatScores) -> BarGrid:
    spans = without_double_time(bar_spans(scores), scores) or _default_spans(scores.duration)
    beats = [
        span.start + span.seconds * beat / span.beats
        for span in spans
        for beat in range(span.beats)
    ]
    end = spans[-1].start + spans[-1].seconds
    return BarGrid((*beats, end), tuple(span.beats for span in spans))


def _default_spans(duration: float) -> list[BarSpan]:
    seconds = DEFAULT_LENGTH * 60 / DEFAULT_TEMPO
    return [
        BarSpan(index * seconds, seconds, DEFAULT_LENGTH)
        for index in range(int(duration // seconds) + 1)
    ]
