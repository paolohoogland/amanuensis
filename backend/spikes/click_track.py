import argparse
from collections import Counter
from itertools import pairwise
from pathlib import Path

import numpy as np
import soundfile as sf
from beat_this.inference import File2Beats
from beat_this.preprocessing import load_audio

from amanuensis.adapters.demucs_separator import detect_devices
from amanuensis.device import resolve_device

CLICK_SECONDS = 0.04


def click(rate: int, frequency: float, level: float) -> np.ndarray:
    time = np.arange(int(rate * CLICK_SECONDS)) / rate
    return level * np.sin(2 * np.pi * frequency * time) * np.exp(-time * 80)


def overlay(song: np.ndarray, rate: int, beats: np.ndarray, downbeats: np.ndarray) -> np.ndarray:
    track = np.zeros(len(song))
    bar, beat = click(rate, 1760, 0.9), click(rate, 880, 0.6)
    first = set(np.round(downbeats, 3))
    for time in beats:
        sound = bar if round(float(time), 3) in first else beat
        start = int(time * rate)
        end = min(start + len(sound), len(track))
        track[start:end] += sound[: end - start]
    mono = song if song.ndim == 1 else song.mean(axis=1)
    return np.clip(0.6 * mono + track, -1.0, 1.0)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("song", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()

    tracker = File2Beats(device=str(resolve_device(detect_devices())))
    beats, downbeats = (np.asarray(times) for times in tracker(str(args.song)))
    song, rate = load_audio(str(args.song))
    sf.write(args.target, overlay(song, rate, beats, downbeats), rate)

    bars = Counter(int(np.sum((beats >= a) & (beats < b))) for a, b in pairwise(downbeats))
    print(f"{args.song.name}: {60 / np.median(np.diff(beats)):.1f} bpm")
    print(f"first beat {beats[0]:.2f} s, first bar {downbeats[0]:.2f} s, {len(downbeats)} bars")
    print("beats per bar:", dict(sorted(bars.items())))


if __name__ == "__main__":
    main()
