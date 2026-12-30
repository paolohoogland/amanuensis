import numpy as np

SECTION = 10.0
QUIETEST = 1e-6


def sections(signal: np.ndarray, rate: int, seconds: float) -> list[np.ndarray]:
    return np.array_split(signal, max(1, round(len(signal) / (seconds * rate))))


def is_silent(signal: np.ndarray) -> bool:
    return bool(np.mean(signal**2) <= QUIETEST)
