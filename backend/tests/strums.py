import numpy as np

from amanuensis.panning import pan_direction

RATE = 44100
SECONDS = 4.0


def strums(seed: int) -> np.ndarray:
    chance = np.random.default_rng(seed)
    sound = chance.normal(scale=0.1, size=int(SECONDS * RATE))
    time = np.arange(len(sound)) / RATE
    strikes = np.sort(chance.uniform(0, SECONDS, int(4 * SECONDS)))
    since = time - np.concatenate([[0.0], strikes])[np.searchsorted(strikes, time)]
    return np.asarray(sound * np.exp(-12 * since), dtype=np.float32)


def placed(sound: np.ndarray, pan: float) -> np.ndarray:
    return np.asarray(sound[:, None] * pan_direction(pan), dtype=np.float32)


def level(signal: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(signal**2) + 1e-20))
