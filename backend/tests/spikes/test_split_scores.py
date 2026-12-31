import numpy as np
import pytest
from split_scores import PERFECT, follow, quality

from tests.strums import placed, strums


def guitar(seed: int, place: float = 0.0) -> np.ndarray:
    return placed(strums(seed), place)


def test_the_true_guitar_is_perfect() -> None:
    assert quality(guitar(1), guitar(1)) == PERFECT


def test_silence_is_as_wrong_as_the_guitar_is_loud() -> None:
    assert quality(np.zeros_like(guitar(1)), guitar(1)) == pytest.approx(0, abs=0.01)


def test_more_of_another_guitar_scores_lower() -> None:
    little, much = (quality(guitar(1) + share * guitar(2), guitar(1)) for share in (0.1, 0.5))

    assert PERFECT > little > much


def test_the_order_of_the_parts_does_not_matter() -> None:
    truths = [guitar(1, -0.5), guitar(2, 0.5)]

    assert follow(truths[::-1], truths) == [PERFECT, PERFECT]


def test_guitars_that_trade_parts_halfway_are_not_followed() -> None:
    first, second = guitar(1, -0.5), guitar(2, 0.5)
    half = len(first) // 2
    traded = [
        np.concatenate([first[:half], second[half:]]),
        np.concatenate([second[:half], first[half:]]),
    ]

    assert max(follow(traded, [first, second])) < 6


def test_a_missing_part_counts_as_silence() -> None:
    first, second = guitar(1, -0.5), guitar(2, 0.5)

    scores = follow([first], [first, second])

    assert scores == [PERFECT, pytest.approx(0, abs=0.01)]


def test_one_guitar_cut_in_two_is_not_perfect() -> None:
    whole = guitar(1)

    (score,) = follow([0.5 * whole, 0.5 * whole], [whole])

    assert score == pytest.approx(6, abs=0.1)
