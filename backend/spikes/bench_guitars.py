import argparse
import zipfile
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from itertools import product
from pathlib import Path

import numpy as np
from bench_split_songs import RATE, SECONDS, Notes, Place, play_again
from guitar_songs import (
    PIECE_SECONDS,
    TONES,
    Moment,
    Song,
    Takes,
    play,
    recording,
    split_at_the_right_places,
)
from note_scores import reference
from split_scores import follow

from amanuensis.guitars.split import split_by_panning
from amanuensis.guitars.unmix import Parts

PLAYERS = {"develop": ("00", "01"), "check": ("04", "05")}
TUNES = ("BN1-129-Eb", "Funk1-114-Ab", "Jazz1-130-D", "Rock1-130-A", "SS1-100-C#")
LEVELS = (0.05, 0.035, 0.04)
WORKERS = 6

Splitter = Callable[[np.ndarray, int], Parts]


@dataclass(frozen=True)
class Case:
    song: Song
    tones: tuple[str, ...] = ("clean", "driven")


HOTEL = (Place(-0.2, "wide"),)
BELL = ((Place(-0.73),), (Place(0.65),))
LEFT, MIDDLE, RIGHT = (Place(-0.6),), (Place(0.0),), (Place(0.6),)
SONGS: dict[str, Case] = {
    "one": Case((Moment(100, ((Place(0.2),),)),), ("clean",)),
    "one, wide": Case((Moment(100, (HOTEL,)),), ("clean",)),
    "one, moves": Case((Moment(60, ((Place(0.35),),)), Moment(40, (MIDDLE,))), ("clean",)),
    "two": Case((Moment(100, (LEFT, RIGHT)),)),
    "two, same sound": Case((Moment(100, (LEFT, RIGHT)),), ("clean", "clean")),
    "two, close": Case((Moment(100, ((Place(-0.15),), (Place(0.2),))),)),
    "two, same place": Case((Moment(100, (MIDDLE, MIDDLE)),)),
    "joins late": Case((Moment(40, (HOTEL, ())), Moment(60, (HOTEL, (Place(0.9),))))),
    "moves": Case(
        (Moment(40, BELL), Moment(25, ((Place(-1.0),), (Place(0.35),))), Moment(35, BELL))
    ),
    "trade places": Case((Moment(50, (LEFT, RIGHT)), Moment(50, (RIGHT, LEFT)))),
    "echo": Case((Moment(100, ((Place(-0.4, "echo"),), RIGHT)),)),
    "both sides": Case((Moment(100, ((Place(-1.0), Place(1.0)), (Place(0.3),))),)),
    "three": Case(
        (Moment(100, ((Place(-0.8),), (Place(0.9),), MIDDLE)),), ("clean", "driven", "dark")
    ),
}


def nothing(stem: np.ndarray, rate: int) -> Parts:
    return [stem]


def today(stem: np.ndarray, rate: int) -> Parts:
    return split_by_panning(stem, rate) or [stem]


SPLITTERS: dict[str, Splitter] = {"nothing": nothing, "today": today}


def second_take(sound: np.ndarray, notes: Notes, random: np.random.Generator) -> np.ndarray:
    pieces = []
    for start in range(0, len(sound) // RATE, SECONDS):
        inside = [(s - start, e - start, p) for s, e, p in notes if start <= s < start + SECONDS]
        piece = sound[start * RATE : (start + SECONDS) * RATE]
        pieces.append(play_again(piece, inside, random)[0])
    return np.concatenate(pieces)


def takes(guitarset: Path, group: str, order: int, case: Case) -> list[Takes]:
    leader, other = PLAYERS[group][order:] + PLAYERS[group][:order]
    parts = ((leader, "comp"), (leader, "solo"), (other, "solo"))
    guitars: list[Takes] = []
    for index, tone in enumerate(case.tones):
        player, part = parts[index]
        pieces = [f"{player}_{tune}" for tune in TUNES]
        played = [recording(guitarset, pieces, part, LEVELS[index])]
        if any(len(moment.guitars[index]) > 1 for moment in case.song):
            notes = notes_of(guitarset, pieces, part)
            played.append(second_take(played[0], notes, np.random.default_rng(order)))
        guitars.append([TONES[tone](take) for take in played])
    return guitars


def notes_of(guitarset: Path, pieces: list[str], part: str) -> Notes:
    with zipfile.ZipFile(guitarset / "annotation.zip") as annotations:
        return [
            (index * PIECE_SECONDS + start, index * PIECE_SECONDS + end, pitch)
            for index, piece in enumerate(pieces)
            for start, end, pitch in reference(annotations, f"{piece}_{part}")
            if start < PIECE_SECONDS
        ]


def measure(guitarset: Path, group: str, name: str, order: int) -> dict[str, list[float]]:
    case = SONGS[name]
    guitars = play(case.song, takes(guitarset, group, order, case), seed=order)
    stem = np.sum(guitars, axis=0).astype(np.float32)
    splits = {label: split(stem, RATE) for label, split in SPLITTERS.items()}
    splits["right places"] = split_at_the_right_places(stem, case.song)
    return {label: follow(parts, guitars) for label, parts in splits.items()}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("guitarset", type=Path)
    parser.add_argument("--group", choices=PLAYERS, default="develop")
    args = parser.parse_args()

    labels = [*SPLITTERS, "right places"]
    jobs = list(product(SONGS, range(len(PLAYERS[args.group]))))
    scores: dict[str, list[dict[str, list[float]]]] = {name: [] for name in SONGS}
    with ProcessPoolExecutor(WORKERS) as pool:
        results = [pool.submit(measure, args.guitarset, args.group, *job) for job in jobs]
        for (name, _), result in zip(jobs, results, strict=True):
            scores[name].append(result.result())

    print(f"{'song':16}" + "".join(f"{label:>14}" for label in labels) + "   each guitar today")
    for name, songs in scores.items():
        means = "".join(f"{np.mean([song[label] for song in songs]):14.1f}" for label in labels)
        each = "  |  ".join(" ".join(f"{score:5.1f}" for score in song["today"]) for song in songs)
        print(f"{name:16}{means}   {each}")


if __name__ == "__main__":
    main()
