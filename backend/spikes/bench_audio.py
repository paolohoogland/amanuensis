import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import ShortTimeFFT
from scipy.signal.windows import hann

RATE = 44100
WINDOW = 4096
FLOOR = 1e-12
FIELDS = ("model", "set", "song", "part", "sdr", "fitted", "bleed", "damage", "highs")
MASTERED = "studio"
HIGHS = (2000, 8000)


def db(wanted: float, unwanted: float) -> float:
    return float(10 * np.log10((wanted + FLOOR) / (unwanted + FLOOR)))


def energy(signal: np.ndarray) -> float:
    return float(np.sum(np.abs(signal) ** 2))


def spectrum(signal: np.ndarray) -> np.ndarray:
    transform = ShortTimeFFT(hann(WINDOW, sym=False), hop=WINDOW // 4, fs=RATE)
    return np.asarray(transform.stft(signal.mean(axis=1)))


def explain(guess: np.ndarray, truth: np.ndarray, others: np.ndarray) -> tuple[float, float]:
    kept = bled = damaged = 0.0
    for found, wanted, unwanted in zip(guess, truth, others, strict=True):
        basis = np.stack([wanted, unwanted], axis=1)
        gains, *_ = np.linalg.lstsq(basis, found, rcond=1e-6)
        kept += energy(gains[0] * wanted)
        bled += energy(gains[1] * unwanted)
        damaged += energy(found - basis @ gains)
    return db(kept, bled), db(kept + bled, damaged)


def fitted(guess: np.ndarray, truth: np.ndarray) -> float:
    power = np.sum(np.abs(truth) ** 2, axis=1) + FLOOR
    gains = np.sum(np.conj(truth) * guess, axis=1) / power
    kept = gains[:, None] * truth
    return db(energy(kept), energy(guess - kept))


def share(signal: np.ndarray, band: np.ndarray) -> float:
    return energy(signal[band]) / (energy(signal) + FLOOR)


def measure(job: tuple[str, str, Path, Path]) -> list[dict[str, str | float]]:
    model, group, song, stems = job
    mix = sf.read(song / "mix.wav", dtype="float32", always_2d=True)[0]
    rows: list[dict[str, str | float]] = []
    for path in sorted(stems.glob("*.wav")) if stems.exists() else []:
        if not (song / path.name).exists():
            continue
        truth = sf.read(song / path.name, dtype="float32", always_2d=True)[0]
        guess = sf.read(path, dtype="float32", always_2d=True)[0]
        length = min(len(truth), len(guess), len(mix))
        truth, guess = truth[:length], guess[:length]
        wanted, found = spectrum(truth), spectrum(guess)
        sdr = bleed = damage = float("nan")
        if not group.startswith(MASTERED):
            sdr = db(energy(truth), energy(truth - guess))
            bleed, damage = explain(found, wanted, spectrum(mix[:length] - truth))
        frequencies = np.fft.rfftfreq(WINDOW, 1 / RATE)
        band = (frequencies >= HIGHS[0]) & (frequencies < HIGHS[1])
        rows.append(
            {
                "model": model,
                "set": group,
                "song": song.name,
                "part": path.stem,
                "sdr": sdr,
                "fitted": fitted(found, wanted),
                "bleed": bleed,
                "damage": damage,
                "highs": db(share(found, band), share(wanted, band)),
            }
        )
    return rows


def scored(path: Path) -> list[dict[str, str | float]]:
    if not path.exists():
        return []
    with path.open() as file:
        return [
            {k: float(v) if k in FIELDS[4:] else v for k, v in row.items()}
            for row in csv.DictReader(file)
        ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("bench", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    rows = scored(args.out)
    known = {(row["model"], row["set"], row["song"]) for row in rows}
    jobs = [
        (model.name, group.name, args.bench / "songs" / group.name / song.name, song)
        for model in sorted((args.bench / "stems").iterdir())
        for group in sorted(model.iterdir())
        for song in sorted(group.iterdir())
        if (model.name, group.name, song.name) not in known and len(list(song.glob("*.wav"))) > 0
    ]
    with ProcessPoolExecutor(2) as pool:
        rows += [row for found in pool.map(measure, jobs) for row in found]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="") as file:
        writer = csv.DictWriter(file, FIELDS)
        writer.writeheader()
        writer.writerows(
            {k: round(v, 2) if isinstance(v, float) else v for k, v in row.items()} for row in rows
        )
    summary: dict[tuple[str, str, str], list[list[float]]] = {}
    for row in rows:
        key = (str(row["set"]), str(row["part"]), str(row["model"]))
        summary.setdefault(key, []).append([float(row[f]) for f in FIELDS[4:]])
    print(
        f"{'set':<24}{'part':<8}{'model':<22}{'songs':>6}"
        + "".join(f"{name:>9}" for name in FIELDS[4:])
    )
    for (group, part, model), values in sorted(summary.items()):
        medians = np.median(values, axis=0)
        print(
            f"{group:<24}{part:<8}{model:<22}{len(values):>6}"
            + "".join(f"{value:>9.2f}" for value in medians)
        )


if __name__ == "__main__":
    main()
