import argparse
from collections import Counter
from pathlib import Path

import numpy as np
from beat_this.inference import File2Beats

from amanuensis.adapters.demucs_separator import detect_devices
from amanuensis.device import resolve_device


def bar_starts(beats: np.ndarray, downbeats: np.ndarray, beats_per_bar: int) -> np.ndarray:
    nearest = [int(np.abs(beats - time).argmin()) % beats_per_bar for time in downbeats]
    phase = Counter(nearest).most_common(1)[0][0]
    return beats[phase::beats_per_bar]


def tex(title: str, beats: np.ndarray, starts: np.ndarray, beats_per_bar: int) -> str:
    tempo = round(60 / float(np.median(np.diff(beats))))
    lines = [
        f'\\title "{title}"',
        f"\\tempo {tempo}",
        '\\track "Guitar 1"',
        "\\staff {tabs}",
        "\\tuning (E4 B3 G3 D3 A2 E2)",
        f"\\ts ({beats_per_bar} 4)",
    ]
    rest = " ".join(["2.3"] * (beats_per_bar - 1))
    for index, start in enumerate(starts[:-1]):
        lines.append(f"\\sync ({index} 0 {round(start * 1000)}) :4 0.6 {rest} |")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("song", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--beats-per-bar", type=int, default=4)
    args = parser.parse_args()

    tracker = File2Beats(device=str(resolve_device(detect_devices())))
    beats, downbeats = (np.asarray(times) for times in tracker(str(args.song)))
    starts = bar_starts(beats, downbeats, args.beats_per_bar)
    args.target.write_text(tex(args.song.stem, beats, starts, args.beats_per_bar))
    print(f"{len(starts) - 1} bars from {starts[0]:.2f} s")


if __name__ == "__main__":
    main()
