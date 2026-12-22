import numpy as np
import pytest

from amanuensis.domain.beat_scores import BeatScores


def test_the_scores_last_as_long_as_the_song() -> None:
    scores = BeatScores(np.zeros(100), np.zeros(100), np.zeros(100), rate=50)

    assert scores.duration == pytest.approx(2.0)


@pytest.mark.parametrize("sizes", [(0, 0, 0), (10, 9, 10), (10, 10, 9)])
def test_every_moment_needs_every_score(sizes: tuple[int, int, int]) -> None:
    beat, bar, onset = (np.zeros(size) for size in sizes)

    with pytest.raises(ValueError, match="scores"):
        BeatScores(beat, bar, onset, rate=50)
