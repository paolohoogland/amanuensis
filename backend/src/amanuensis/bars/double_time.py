import numpy as np

from amanuensis.bars.path import BarSpan
from amanuensis.domain.beat_scores import BeatScores

SAME_TEMPO = 0.05
NEARBY = 0.05


def without_double_time(spans: list[BarSpan], scores: BeatScores) -> list[BarSpan]:
    return [
        span
        for passage in _passages(spans)
        for span in (_joined(passage, scores) if _is_double_time(passage, spans) else passage)
    ]


def _passages(spans: list[BarSpan]) -> list[list[BarSpan]]:
    passages: list[list[BarSpan]] = []
    for span in spans:
        if passages and _continues(passages[-1][0], span):
            passages[-1].append(span)
        else:
            passages.append([span])
    return passages


def _continues(first: BarSpan, span: BarSpan) -> bool:
    return first.beats == span.beats and _close(first.tempo, span.tempo)


def _is_double_time(passage: list[BarSpan], spans: list[BarSpan]) -> bool:
    tempo = passage[0].tempo
    return _seconds_at(tempo / 2, spans) > _seconds_at(tempo, spans)


def _seconds_at(tempo: float, spans: list[BarSpan]) -> float:
    return sum(span.seconds for span in spans if _close(tempo, span.tempo))


def _close(tempo: float, other: float) -> bool:
    return abs(other / tempo - 1) <= SAME_TEMPO


def _joined(passage: list[BarSpan], scores: BeatScores) -> list[BarSpan]:
    first = max((0, 1), key=lambda offset: _clarity(passage[offset::2], scores))
    pairs = zip(passage[first::2], passage[first + 1 :: 2], strict=False)
    joined = [BarSpan(one.start, one.seconds + two.seconds, one.beats) for one, two in pairs]
    left_over = passage[first + 2 * len(joined) :]
    return [*map(_halved, passage[:first]), *joined, *map(_halved, left_over)]


def _clarity(spans: list[BarSpan], scores: BeatScores) -> float:
    reach = round(NEARBY * scores.rate)
    frames = [round(span.start * scores.rate) for span in spans if span.start >= 0]
    heard = [scores.bar_start[max(0, frame - reach) : frame + reach + 1] for frame in frames]
    return float(np.mean([nearby.max() for nearby in heard if len(nearby)] or [-np.inf]))


def _halved(span: BarSpan) -> BarSpan:
    beats = span.beats // 2 if span.beats == 4 else span.beats
    return BarSpan(span.start, span.seconds, beats)
