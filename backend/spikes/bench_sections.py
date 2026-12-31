import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

import numpy as np
from bench_split_songs import PIECES, RATE, Place
from guitar_songs import Moment, Song, edges, play, recording, split_at_the_right_places

from amanuensis.guitars.places import find_guitars
from amanuensis.guitars.sections import unmix_sections
from amanuensis.guitars.unmix import unmix_guitars

LEVELS = (0.05, 0.035)
ORDERS = 3
WORKERS = 6
SILENCE = 1e-12


HOTEL = Place(-0.2, "wide")
BELL = ((Place(-0.73),), (Place(0.65),))
STEADY = ((Place(-0.33),), (Place(0.43),))
SONGS: dict[str, Song] = {
    "steady": (Moment(100, STEADY),),
    "late": (Moment(40, ((Place(-0.33),), ())), Moment(60, STEADY)),
    "late, wide": (Moment(40, ((HOTEL,), ())), Moment(60, ((HOTEL,), (Place(0.9),)))),
    "moving": (
        Moment(40, BELL),
        Moment(25, ((Place(-1.0),), (Place(0.35),))),
        Moment(35, BELL),
    ),
    "one": (Moment(100, ((Place(0.2),), ())),),
    "one, moving": (Moment(60, ((Place(0.35),), ())), Moment(40, ((Place(0.0),), ()))),
}


def leak(stem: np.ndarray, part: np.ndarray, truth: np.ndarray) -> float:
    wrong = np.mean((part - truth) ** 2) + SILENCE
    return float(10 * np.log10(wrong / (np.mean(stem**2) + SILENCE)))


def measure(guitarset: Path, group: str, name: str, order: int) -> list[list[float]]:
    pieces = [*PIECES[group][order:], *PIECES[group][:order]]
    comp, solo = (
        recording(guitarset, pieces, part, level)
        for part, level in zip(("comp", "solo"), LEVELS, strict=True)
    )
    song = SONGS[name]
    first, second = play(song, [[comp], [solo]], seed=order)
    stem = (first + second).astype(np.float32)
    places = find_guitars(stem, RATE)
    whole = stem, np.zeros_like(stem)
    splits = (
        unmix_guitars(stem, RATE, places) if places else whole,
        unmix_sections(stem, RATE, places) if places else whole,
        split_at_the_right_places(stem, song),
    )
    return [
        [leak(stem[start:end], part[start:end], first[start:end]) for part, *_ in splits]
        for start, end in edges(song)
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("guitarset", type=Path)
    parser.add_argument("--group", choices=PIECES, default="develop")
    args = parser.parse_args()

    jobs = list(product(SONGS, range(ORDERS)))
    leaks: dict[str, list[list[list[float]]]] = {name: [] for name in SONGS}
    with ProcessPoolExecutor(WORKERS) as pool:
        results = [pool.submit(measure, args.guitarset, args.group, *job) for job in jobs]
        for (name, _), result in zip(jobs, results, strict=True):
            leaks[name].append(result.result())

    print(f"{'song':12} {'moment':>9} {'guitars':>7} {'today':>7} {'section':>7} {'right':>7}")
    for name, songs in leaks.items():
        for moment, (start, end), values in zip(
            SONGS[name], edges(SONGS[name]), np.array(songs).swapaxes(0, 1), strict=True
        ):
            guitars = sum(map(bool, moment.guitars))
            means = " ".join(f"{value:7.1f}" for value in values.mean(axis=0))
            each = " ".join(f"{value:6.1f}" for value in values[:, 1])
            print(
                f"{name:12} {start // RATE:3}-{end // RATE:3} s {guitars:7} {means}"
                f"  each song per section {each}"
            )


if __name__ == "__main__":
    main()
