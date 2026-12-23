import argparse
import json
from pathlib import Path

import numpy as np
import soundfile as sf

SHIFTS = (-24, -12, 0, 12, 24)
LONGEST = 0.4


def comb(piece: np.ndarray, rate: int, midi: int) -> float:
    size = 1 << 16
    power = np.abs(np.fft.rfft(piece * np.hanning(len(piece)), size)) ** 2
    base = 440 * 2 ** ((midi - 69) / 12)

    def near(hertz: float) -> float:
        centre, width = hertz * size / rate, max(2.0, hertz * 0.02 * size / rate)
        return float(power[int(centre - width) : int(centre + width) + 1].max(initial=0))

    odd = sum(near(base * k) for k in (1, 3, 5))
    between = sum(near(base * (k + 0.5)) for k in (0, 1, 2))
    return float(np.log10((odd + 1e-12) / (between + 1e-12)))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("bench", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()

    for song in sorted((args.bench / "songs").glob("*/*/notes.json")):
        notes = json.loads(song.read_text())
        line = []
        for part, played in notes.items():
            signal, rate = sf.read(song.parent / f"{part}.wav", dtype="float32", always_2d=True)
            mono = signal.mean(axis=1)
            starts = np.array([note[0] for note in played])
            alone = [
                note
                for note in played
                if note[1] - note[0] > 0.15
                and np.sum(np.abs(starts - note[0]) < 0.05) == 1
                and sum(o[0] < note[1] and o[1] > note[0] for o in played) <= 2
            ][:60]
            pieces = [
                (mono[int(s * rate) : int(min(e, s + LONGEST) * rate)], pitch)
                for s, e, pitch in alone
            ]
            right = {
                shift: np.mean([comb(piece, rate, pitch + shift) > 0 for piece, pitch in pieces])
                if pieces
                else float("nan")
                for shift in SHIFTS
            }
            line.append(
                f"{part} ({len(pieces)}) "
                + " ".join(f"{shift:+d}:{value:.2f}" for shift, value in right.items())
            )
        print(f"{song.parent.parent.name:<12}{song.parent.name[:34]:<36}" + " | ".join(line))


if __name__ == "__main__":
    main()
