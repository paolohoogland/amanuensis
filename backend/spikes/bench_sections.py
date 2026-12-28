import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from itertools import accumulate, product
from pathlib import Path

import numpy as np
import soundfile as sf
from bench_split_songs import PIECES, RATE, Place, place
from scipy.signal import resample_poly

from amanuensis.guitar_split import split_by_panning
from amanuensis.guitar_unmix import unmix_guitars

PIECE_SECONDS = 20
LEVELS = (0.05, 0.035)
FADE = int(0.01 * RATE)
ORDERS = 3
WORKERS = 4
SILENCE = 1e-12


@dataclass(frozen=True)
class Moment:
    seconds: float
    places: tuple[Place, Place | None]


Song = tuple[Moment, ...]
Guitars = tuple[np.ndarray, np.ndarray]

HOTEL = Place(-0.2, "wide")
BELL = (Place(-0.73), Place(0.65))
SONGS: dict[str, Song] = {
    "steady": (Moment(100, (Place(-0.33), Place(0.43))),),
    "late": (
        Moment(40, (Place(-0.33), None)),
        Moment(60, (Place(-0.33), Place(0.43))),
    ),
    "late, wide": (Moment(40, (HOTEL, None)), Moment(60, (HOTEL, Place(0.9)))),
    "moving": (
        Moment(40, BELL),
        Moment(25, (Place(-1.0), Place(0.35))),
        Moment(35, BELL),
    ),
    "one": (Moment(100, (Place(0.2), None)),),
    "one, moving": (Moment(60, (Place(0.35), None)), Moment(40, (Place(0.0), None))),
}


def edges(song: Song) -> list[tuple[int, int]]:
    ends = [int(end * RATE) for end in accumulate(moment.seconds for moment in song)]
    return list(zip([0, *ends], ends, strict=False))


def play(song: Song, recordings: Guitars, seed: int) -> Guitars:
    random = np.random.default_rng(seed)
    first, second = (np.zeros((len(sound), 2)) for sound in recordings)
    for moment, (start, end) in zip(song, edges(song), strict=True):
        for guitar, sound, where in zip((first, second), recordings, moment.places, strict=True):
            if where is not None:
                guitar[start:] += place(only(sound, start, end)[start:], where, random)
    return first, second


def only(sound: np.ndarray, start: int, end: int) -> np.ndarray:
    times = np.arange(len(sound))
    return np.asarray(sound * np.clip(np.minimum(times - start, end - times) / FADE, 0, 1))


def split_today(stem: np.ndarray) -> Guitars:
    return split_by_panning(stem, RATE) or (stem, np.zeros_like(stem))


def split_at_the_right_places(stem: np.ndarray, song: Song) -> Guitars:
    first, second = np.zeros((2, *stem.shape), dtype=np.float32)
    for moment, (start, end) in zip(song, edges(song), strict=True):
        part = stem[start:end].astype(np.float32)
        low, high = moment.places
        if high is None:
            first[start:end] = part
        else:
            first[start:end], second[start:end] = unmix_guitars(part, RATE, low.pan, high.pan)
    return first, second


def leak(stem: np.ndarray, part: np.ndarray, truth: np.ndarray) -> float:
    wrong = np.mean((part - truth) ** 2) + SILENCE
    return float(10 * np.log10(wrong / (np.mean(stem**2) + SILENCE)))


def recording(guitarset: Path, pieces: list[str], part: str, level: float) -> np.ndarray:
    sounds = []
    for piece in pieces:
        signal, rate = sf.read(guitarset / "audio" / f"{piece}_{part}_mic.wav")
        signal = resample_poly(signal, RATE, rate) if rate != RATE else signal
        sound = only(signal[: PIECE_SECONDS * RATE], 0, PIECE_SECONDS * RATE)
        sounds.append(level * sound / np.sqrt(np.mean(sound**2)))
    return np.concatenate(sounds)


def measure(guitarset: Path, group: str, name: str, order: int) -> list[tuple[float, float]]:
    pieces = [*PIECES[group][order:], *PIECES[group][:order]]
    comp, solo = (
        recording(guitarset, pieces, part, level)
        for part, level in zip(("comp", "solo"), LEVELS, strict=True)
    )
    song = SONGS[name]
    first, second = play(song, (comp, solo), seed=order)
    stem = first + second
    splits = split_today(stem.astype(np.float32)), split_at_the_right_places(stem, song)
    return [
        (
            leak(stem[start:end], splits[0][0][start:end], first[start:end]),
            leak(stem[start:end], splits[1][0][start:end], first[start:end]),
        )
        for start, end in edges(song)
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("guitarset", type=Path)
    parser.add_argument("--group", choices=PIECES, default="develop")
    args = parser.parse_args()

    jobs = list(product(SONGS, range(ORDERS)))
    with ProcessPoolExecutor(WORKERS) as pool:
        results = pool.map(
            measure,
            *zip(*((args.guitarset, args.group, name, order) for name, order in jobs), strict=True),
        )
        leaks: dict[str, list[list[tuple[float, float]]]] = {name: [] for name in SONGS}
        for (name, _), result in zip(jobs, results, strict=True):
            leaks[name].append(result)

    print(f"{'song':12} {'moment':>9} {'guitars':>7} {'today':>7} {'right':>7}  each song today")
    for name, songs in leaks.items():
        table = np.array(songs)
        for index, (moment, (start, end)) in enumerate(
            zip(SONGS[name], edges(SONGS[name]), strict=True)
        ):
            guitars = 1 if moment.places[1] is None else 2
            today, right = table[:, index].mean(axis=0)
            every = " ".join(f"{value:6.1f}" for value in table[:, index, 0])
            print(
                f"{name:12} {start // RATE:3}-{end // RATE:3} s {guitars:7} "
                f"{today:7.1f} {right:7.1f}  {every}"
            )


if __name__ == "__main__":
    main()
