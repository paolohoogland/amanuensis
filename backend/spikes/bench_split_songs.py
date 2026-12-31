import argparse
import json
import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf
from note_scores import reference
from scipy.signal import butter, fftconvolve, resample_poly, sosfilt

from amanuensis.guitars.panning import pan_direction

RATE = 44100
SECONDS = 10
TAPS = 512
ECHOES = 3
ECHO_DELAY = 0.35
ECHO_LEVEL = 0.4
PIECES = {
    "develop": (
        "00_BN1-129-Eb",
        "01_Funk1-114-Ab",
        "02_Jazz1-130-D",
        "00_Rock1-130-A",
        "01_SS1-100-C#",
    ),
    "check": (
        "03_BN1-129-Eb",
        "04_Funk1-114-Ab",
        "05_Jazz1-130-D",
        "04_Rock1-130-A",
        "05_SS1-100-C#",
    ),
}
Notes = list[tuple[float, float, int]]


@dataclass(frozen=True)
class Place:
    pan: float
    effect: str = "dry"


SINGLE = {
    "dry": Place(0.2),
    "wide": Place(-0.3, "wide"),
    "chorus": Place(0.0, "chorus"),
}
PAIRS = {
    "near": (Place(-0.15), Place(0.25)),
    "mid": (Place(-0.33), Place(0.43)),
    "wide": (Place(0.2, "wide"), Place(0.8)),
}


def load(source: Path, name: str) -> tuple[np.ndarray, Notes]:
    signal, rate = sf.read(source / "audio" / f"{name}_mic.wav")
    signal = resample_poly(signal, RATE, rate) if rate != RATE else signal
    with zipfile.ZipFile(source / "annotation.zip") as annotations:
        notes = reference(annotations, name)
    return cut(signal, notes)


def cut(signal: np.ndarray, notes: Notes) -> tuple[np.ndarray, Notes]:
    piece = np.zeros(SECONDS * RATE)
    piece[: len(signal)] = signal[: SECONDS * RATE]
    kept = [(s, min(e, SECONDS), p) for s, e, p in notes if s < SECONDS - 0.2]
    return piece / np.sqrt(np.mean(piece**2)) * 0.05, kept


def strike_again(strike: np.ndarray, random: np.random.Generator) -> np.ndarray:
    ratio = 2 ** (random.normal(0.002, 0.003))
    detuned = np.interp(np.arange(len(strike)) * ratio, np.arange(len(strike)), strike)
    points = np.linspace(0, 1, 40)
    bins = np.linspace(0, 1, TAPS // 2 + 1)
    gain = 10 ** (np.interp(bins, points, random.normal(0, 4, len(points))) / 20)
    phase = np.interp(bins, points, np.cumsum(random.normal(0, 1.2, len(points))))
    body = np.fft.fftshift(np.fft.irfft(gain * np.exp(1j * (phase + random.uniform(0, 2 * np.pi)))))
    return fftconvolve(detuned, body * np.hanning(TAPS), mode="same")


def play_again(
    signal: np.ndarray, notes: Notes, random: np.random.Generator
) -> tuple[np.ndarray, Notes]:
    fade = int(0.01 * RATE)
    starts: list[float] = []
    for start, _, _ in notes:
        if not starts or start - starts[-1] > 0.05:
            starts.append(start)
    shifts = np.clip(random.normal(0.012, 0.015, len(starts)), -0.03, 0.045)
    edges = [0, *(max(int((start - 0.012) * RATE), 0) for start in starts), len(signal)]
    moved = [0, *(int(shift * RATE) for shift in shifts)]
    again = np.zeros_like(signal)
    weight = np.zeros_like(signal)
    for index, shift in enumerate(moved):
        first = edges[index] + shift
        last = edges[index + 1] + (moved[index + 1] if index + 1 < len(moved) else 0) + fade
        target = np.arange(max(first, 0), min(max(last, first), len(signal)))
        target = target[(target - shift >= 0) & (target - shift < len(signal))]
        if not len(target):
            continue
        ramp = np.minimum(1, np.minimum(target - first + 1, last - target) / fade)
        again[target] += ramp * strike_again(signal[target - shift], random)
        weight[target] += ramp
    again /= np.maximum(weight, 1)
    bright = sosfilt(butter(1, 1500, "high", fs=RATE, output="sos"), again)
    later = [
        (max(s + shifts[np.searchsorted(starts, s, "right") - 1], 0), e + 0.012, p)
        for s, e, p in notes
    ]
    return cut(again + 0.5 * bright, sorted(later))


def tail(signal: np.ndarray, decay: float, level: float, random: np.random.Generator) -> np.ndarray:
    length = int(5 * decay * RATE)
    shape = np.exp(-np.arange(length) / (decay * RATE))
    room = np.stack(
        [fftconvolve(signal, random.standard_normal(length) * shape)[: len(signal)] for _ in "lr"],
        axis=1,
    )
    loudness = np.sqrt(np.mean(signal**2) / np.mean(room**2) / 2)
    return np.asarray(room * loudness * 10 ** (level / 20))


def delayed(signal: np.ndarray, seconds: np.ndarray | float) -> np.ndarray:
    times = np.arange(len(signal))
    return np.interp(times - np.asarray(seconds) * RATE, times, signal, left=0.0)


def place(signal: np.ndarray, where: Place, random: np.random.Generator) -> np.ndarray:
    direct = np.outer(signal, pan_direction(where.pan))
    if where.effect == "wide":
        echoes = np.stack([0.4 * delayed(signal, 0.29), 0.3 * delayed(signal, 0.43)], axis=1)
        return np.asarray(direct + echoes + tail(signal, 0.12, -5, random))
    if where.effect == "chorus":
        wave = 0.012 + 0.004 * np.sin(2 * np.pi * 0.6 * np.arange(len(signal)) / RATE)
        copy = sosfilt(butter(1, 3000, "low", fs=RATE, output="sos"), delayed(signal, wave))
        return np.stack([signal, copy], axis=1) + tail(signal, 0.05, -15, random)
    if where.effect == "echo":
        for count in range(1, ECHOES + 1):
            side = pan_direction(where.pan * (-1) ** count)
            direct += ECHO_LEVEL**count * np.outer(delayed(signal, ECHO_DELAY * count), side)
    return np.asarray(direct + tail(signal, 0.05, -19, random))


def write(folder: Path, guitars: list[np.ndarray], notes: list[Notes]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for index, guitar in enumerate(guitars):
        sf.write(folder / f"true_{index}.wav", guitar, RATE, subtype="FLOAT")
    sf.write(folder / "guitar.wav", np.sum(guitars, axis=0), RATE, subtype="FLOAT")
    (folder / "notes.json").write_text(json.dumps(notes))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("guitarset", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()

    for group, pieces in PIECES.items():
        for seed, piece in enumerate(pieces):
            random = np.random.default_rng(seed)
            rhythm, rhythm_notes = load(args.guitarset, f"{piece}_comp")
            lead, lead_notes = load(args.guitarset, f"{piece}_solo")
            again, again_notes = play_again(rhythm, rhythm_notes, random)
            for name, where in SINGLE.items():
                write(
                    args.target / group / f"one-{name}-{piece}",
                    [place(rhythm, where, random)],
                    [rhythm_notes],
                )
            for name, (first, second) in PAIRS.items():
                here = place(rhythm, first, random)
                for kind, other, other_notes in (
                    ("lead", 0.7 * lead, lead_notes),
                    ("twice", again, again_notes),
                ):
                    write(
                        args.target / group / f"{kind}-{name}-{piece}",
                        [here, place(other, second, random)],
                        [rhythm_notes, other_notes],
                    )
        print(f"{group}: {len(list((args.target / group).iterdir()))} songs")


if __name__ == "__main__":
    main()
