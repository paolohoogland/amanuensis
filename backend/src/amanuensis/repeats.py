import numpy as np

from amanuensis.grips import Grips

WINDOW = 5
SHARPNESS = 2
LARGEST_REGRET = 1.0


def likeness(chords: list[set[int]]) -> np.ndarray:
    pitches = sorted(set().union(*chords))
    played = np.array([[pitch in chord for pitch in pitches] for chord in chords], dtype=float)
    alike: np.ndarray = np.maximum(_overlap(_before(played)), _overlap(_before(played[::-1])[::-1]))
    alike **= SHARPNESS
    np.fill_diagonal(alike, 1)
    return alike


def agree(chords: list[Grips], regret: list[np.ndarray], alike: np.ndarray) -> list[np.ndarray]:
    wishes = [np.zeros(len(chord.shapes)) for chord in chords]
    uses: dict[int, list[tuple[int, int]]] = {}
    for index, chord in enumerate(chords):
        for voice, note in enumerate(chord.notes):
            uses.setdefault(note.pitch.midi, []).append((index, voice))
    for places in uses.values():
        held = [
            np.array([shape[voice].string for shape in chords[index].shapes])
            for index, voice in places
        ]
        strings = 1 + max(int(string.max()) for string in held)
        costs = np.full((len(places), strings), LARGEST_REGRET)
        for row, (index, _) in enumerate(places):
            np.minimum.at(costs[row], held[row], regret[index])
        indices = [index for index, _ in places]
        weights = alike[np.ix_(indices, indices)]
        support = weights.sum(axis=1, keepdims=True)
        shared = weights @ costs / support
        shared = (shared - shared.min(axis=1, keepdims=True)) * (1 - 1 / support)
        for row, index in enumerate(indices):
            wishes[index] += shared[row][held[row]]
    return wishes


def _before(played: np.ndarray) -> np.ndarray:
    sums = np.vstack([np.zeros((WINDOW + 1, played.shape[1])), played.cumsum(axis=0)])
    counts: np.ndarray = sums[WINDOW:-1] - sums[: -WINDOW - 1]
    return counts


def _overlap(counts: np.ndarray) -> np.ndarray:
    levels = np.hstack([counts >= level for level in range(1, WINDOW + 1)]).astype(float)
    sizes = counts.sum(axis=1)
    overlap: np.ndarray = levels @ levels.T / np.maximum(1, np.maximum.outer(sizes, sizes))
    return overlap
