from collections.abc import Sequence

import numpy as np
from scipy.optimize import linear_sum_assignment

PERFECT = 30.0


def quality(part: np.ndarray, truth: np.ndarray) -> float:
    guitar, wrong = np.sum(truth**2), np.sum((part - truth) ** 2)
    return float(10 * np.log10(guitar / max(wrong, guitar * 10 ** (-PERFECT / 10))))


def follow(parts: Sequence[np.ndarray], truths: Sequence[np.ndarray]) -> list[float]:
    missing = max(len(truths) - len(parts), 0)
    heard = [*parts, *[np.zeros_like(truths[0])] * missing]
    scores = np.array([[quality(part, truth) for part in heard] for truth in truths])
    guitars, chosen = linear_sum_assignment(scores, maximize=True)
    return [float(score) for score in scores[guitars, chosen]]
