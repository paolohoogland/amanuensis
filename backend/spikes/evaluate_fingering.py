import argparse
import itertools
import json
import zipfile
from pathlib import Path

import numpy as np

from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch
from amanuensis.domain.tuning import STANDARD, Position
from amanuensis.tablature import fingering

WEIGHTS = {
    "MOVE_COST": (0.5, 1.0, 2.0),
    "HEIGHT_COST": (0.0, 0.03, 0.06, 0.1, 0.2),
    "STRETCH_COST": (0.2, 0.5, 1.0),
    "STRING_COST": (0.0, 0.2, 0.5),
}

Excerpt = list[tuple[Note, Position]]


def played(annotations: zipfile.ZipFile, name: str) -> Excerpt:
    document = json.loads(annotations.read(name))
    strings = [a for a in document["annotations"] if a["namespace"] == "note_midi"]
    notes = []
    for number, annotation in zip(range(6, 0, -1), strings, strict=True):
        for event in annotation["data"]:
            pitch = Pitch(round(event["value"]))
            fret = pitch.midi - STANDARD.strings[number - 1].midi
            end = event["time"] + event["duration"]
            notes.append((Note(event["time"], end, pitch, 0.8), Position(number, fret)))
    return sorted(notes)


def accuracy(excerpt: Excerpt) -> float:
    truth = {(note.start, note.pitch.midi): position for note, position in excerpt}
    tab = fingering.finger([note for note, _ in excerpt], STANDARD)
    right = sum(truth[(n.note.start, n.note.pitch.midi)] == n.position for n in tab.notes)
    return right / len(excerpt)


def lowest_fret(excerpt: Excerpt) -> float:
    right = sum(
        min(STANDARD.positions(note.pitch), key=lambda p: p.fret, default=None) == position
        for note, position in excerpt
    )
    return right / len(excerpt)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("guitarset_dir", type=Path)
    parser.add_argument("--search", action="store_true")
    args = parser.parse_args()

    names = [path.stem.removesuffix("_mic") for path in (args.guitarset_dir / "audio").glob("*")]
    with zipfile.ZipFile(args.guitarset_dir / "annotation.zip") as annotations:
        excerpts = {name: played(annotations, f"{name}.jams") for name in sorted(names)}
    ours, baseline = {}, {}
    for name, excerpt in excerpts.items():
        ours[name], baseline[name] = accuracy(excerpt), lowest_fret(excerpt)
    for part in ("solo", "comp"):
        group = [name for name in excerpts if name.endswith(part)]
        print(
            f"{part}: ours {np.mean([ours[name] for name in group]):.3f},"
            f" always lowest fret {np.mean([baseline[name] for name in group]):.3f}"
        )
    if args.search:
        search(excerpts)


def search(excerpts: dict[str, Excerpt]) -> None:
    players = sorted({name[:2] for name in excerpts})
    grid = list(itertools.product(*WEIGHTS.values()))
    table = np.zeros((len(grid), len(players)))
    for row, values in enumerate(grid):
        for name, value in zip(WEIGHTS, values, strict=True):
            setattr(fingering, name, value)
        for column, player in enumerate(players):
            group = [excerpt for name, excerpt in excerpts.items() if name.startswith(player)]
            table[row, column] = np.mean([accuracy(excerpt) for excerpt in group])
    unseen = []
    for column in range(len(players)):
        others = np.delete(table, column, axis=1).mean(axis=1)
        unseen.append(table[others.argmax(), column])
    print("expected on an unseen player:", np.round(np.mean(unseen), 3), np.round(unseen, 2))
    print("best over all players:", *WEIGHTS)
    for row in table.mean(axis=1).argsort()[::-1][:6]:
        print(f"{table[row].mean():.3f}", grid[row], np.round(table[row], 2))


if __name__ == "__main__":
    main()
