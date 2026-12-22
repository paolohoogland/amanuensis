import argparse
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

import numpy as np
import torch
from beat_this.inference import Spect2Frames

from amanuensis.adapters.beat_this_tracker import onset_strength
from amanuensis.adapters.demucs_separator import detect_devices
from amanuensis.bar_grid import bar_grid
from amanuensis.device import resolve_device
from amanuensis.domain.beat_scores import BeatScores

RATE = 50
WINDOW = 0.07


@dataclass(frozen=True)
class Clip:
    scores: np.ndarray
    lines: np.ndarray
    lengths: frozenset[int]


def load(name: str, features: np.ndarray, annotations: Path, model: Spect2Frames) -> Clip | None:
    rows = np.loadtxt(annotations / f"{name}.beats", ndmin=2)
    if rows.shape[1] < 2:
        return None
    starts = np.flatnonzero(rows[:, 1] == 1)
    if len(starts) < 4:
        return None
    spectrogram = torch.from_numpy(features.astype(np.float32)).to(model.device)
    tracks = (*model(spectrogram), onset_strength(spectrogram))
    scores = np.stack([track.cpu().double().numpy() for track in tracks])
    return Clip(scores, rows[starts, 0], frozenset(np.diff(starts).tolist()))


def join(clips: list[Clip], count: int, seed: int = 0) -> list[Clip]:
    chance = np.random.default_rng(seed)
    pools = {length: [c for c in clips if c.lengths == {length}] for length in (3, 4)}
    joined = []
    for _ in range(count if all(pools.values()) else 0):
        scores, lines, now = [], [], 0.0
        for length in chance.permutation([[3, 4, 3], [4, 3, 4]])[0]:
            clip = pools[length][chance.integers(len(pools[length]))]
            stop = min(len(clip.lines) - 1, chance.integers(3, 9))
            first, last = (round(clip.lines[index] * RATE) for index in (0, stop))
            scores.append(clip.scores[:, first:last])
            lines += (clip.lines[:stop] - clip.lines[0] + now).tolist()
            now += (last - first) / RATE
        joined.append(Clip(np.concatenate(scores, axis=1), np.array(lines), frozenset({3, 4})))
    return joined


def bars_right(clip: Clip) -> tuple[int, int]:
    ours = np.array(bar_grid(BeatScores(*clip.scores, RATE)).bar_starts)
    right = 0
    for start, end in pairwise(clip.lines):
        near = ours[(ours > start - WINDOW) & (ours < end + WINDOW)]
        right += len(near) == 2 and near[0] <= start + WINDOW and near[1] >= end - WINDOW
    return right, len(clip.lines) - 1


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("features", type=Path)
    parser.add_argument("annotations", type=Path)
    parser.add_argument("--limit", type=int, default=120)
    args = parser.parse_args()

    model = Spect2Frames(device=str(resolve_device(detect_devices())))
    features = np.load(args.features)
    names = np.random.default_rng(0).permutation(features.files)[: args.limit]
    loaded = [
        load(name.split("/")[0], features[name], args.annotations, model) for name in names.tolist()
    ]
    clips = [clip for clip in loaded if clip is not None]
    groups = {
        "one time signature": [clip for clip in clips if len(clip.lengths) == 1],
        "several": [clip for clip in clips if len(clip.lengths) > 1],
        "joined 3/4 and 4/4": join(clips, 200),
    }
    for group, members in groups.items():
        if members:
            right, total = np.sum([bars_right(clip) for clip in members], axis=0)
            print(f"{group:<20}{len(members):>5} clips {right / total:>7.3f} of {total} bars right")


if __name__ == "__main__":
    main()
