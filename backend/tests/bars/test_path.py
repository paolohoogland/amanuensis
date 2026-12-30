from itertools import pairwise

import numpy as np
import pytest

from amanuensis.bars.path import bar_spans
from amanuensis.domain.beat_scores import BeatScores
from tests.pulse import RATE, song


def test_finds_the_length_and_tempo_of_every_bar() -> None:
    spans = bar_spans(song([5] * 10, bpm=150))[:10]

    assert [span.beats for span in spans] == [5] * 10
    assert [span.tempo for span in spans] == pytest.approx([150] * 10, rel=0.03)


def test_bars_follow_each_other_from_start_to_end() -> None:
    scores = song([4] * 6 + [3] * 8)
    spans = bar_spans(scores)

    assert spans[0].start <= 0
    assert spans[-1].start + spans[-1].seconds >= scores.duration
    assert all(
        early.start + early.seconds == pytest.approx(late.start) for early, late in pairwise(spans)
    )


def test_silence_has_no_bars() -> None:
    silence = BeatScores(np.full(500, -8.0), np.full(500, -8.0), np.zeros(500), RATE)

    assert bar_spans(silence) == []
