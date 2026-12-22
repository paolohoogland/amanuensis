import argparse
from itertools import groupby
from pathlib import Path

import numpy as np
import soundfile as sf
from beat_this.preprocessing import load_audio

from amanuensis.adapters.beat_this_tracker import BeatThisTracker
from amanuensis.adapters.demucs_separator import detect_devices
from amanuensis.bar_grid import BarGrid, bar_grid
from amanuensis.device import resolve_device

CLICK_SECONDS = 0.04


def click(rate: int, frequency: float, level: float) -> np.ndarray:
    time = np.arange(int(rate * CLICK_SECONDS)) / rate
    return level * np.sin(2 * np.pi * frequency * time) * np.exp(-time * 80)


def overlay(song: np.ndarray, rate: int, grid: BarGrid) -> np.ndarray:
    track = np.zeros(len(song))
    bar, beat = click(rate, 1760, 0.9), click(rate, 880, 0.6)
    starts = set(grid.bar_starts)
    for time in grid.beats:
        sound = bar if time in starts else beat
        start = int(time * rate)
        if 0 <= start < len(track):
            track[start : start + len(sound)] += sound[: len(track) - start]
    mono = song if song.ndim == 1 else song.mean(axis=1)
    return np.clip(0.6 * mono + track, -1.0, 1.0)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("song", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()

    grid = bar_grid(BeatThisTracker(resolve_device(detect_devices())).track(args.song))
    song, rate = load_audio(str(args.song))
    sf.write(args.target, overlay(song, rate, grid), rate)

    bars = zip(grid.bar_starts, grid.bar_lengths, grid.tempos, strict=True)
    for length, group in groupby(bars, key=lambda bar: bar[1]):
        section = list(group)
        minutes, seconds = divmod(max(section[0][0], 0), 60)
        tempo = np.median([tempo for _, _, tempo in section])
        print(f"{minutes:.0f}:{seconds:04.1f}  {len(section):>3} bars of {length}/4 at {tempo:.0f}")


if __name__ == "__main__":
    main()
