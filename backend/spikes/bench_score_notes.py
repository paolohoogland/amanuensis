import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from evaluate_transcription import score

FIELDS = (
    "how",
    "source",
    "set",
    "song",
    "part",
    "f1",
    "precision",
    "recall",
    "found",
    "true",
    "seconds",
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("bench", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--common", action="store_true", help="only songs every row has")
    args = parser.parse_args()

    rows = []
    for path in sorted((args.bench / "notes").glob("*/*/*/*/*.json")):
        how, source, group, song = path.parts[-5:-1]
        part = path.stem
        answers = args.bench / "songs" / group / song / "notes.json"
        if not answers.exists():
            continue
        truths = json.loads(answers.read_text())
        heard = json.loads(path.read_text())
        truth, guess = ([tuple(note) for note in notes] for notes in (truths[part], heard["notes"]))
        precision, recall, f1 = score(truth, guess, offsets=False) if guess else (0.0, 0.0, 0.0)
        rows.append(
            (
                how,
                source,
                group,
                song,
                part,
                round(f1, 4),
                round(precision, 4),
                round(recall, 4),
                len(guess),
                len(truth),
                heard["seconds"],
            )
        )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="") as file:
        csv.writer(file).writerows([FIELDS, *rows])

    table: dict[tuple[str, str, str], dict[str, tuple[float, ...]]] = defaultdict(dict)
    for how, source, group, song, part, *values in rows:
        table[(part, group, f"{how} | {source}")][song] = tuple(map(float, values))
    if args.common:
        for part, group in {key[:2] for key in table}:
            same = [set(songs) for key, songs in table.items() if key[:2] == (part, group)]
            shared = set.intersection(*same)
            for key in [key for key in table if key[:2] == (part, group)]:
                table[key] = {song: table[key][song] for song in shared}
    print(
        f"{'part':<8}{'set':<13}{'transcriber | heard from':<46}{'songs':>6}{'F1':>7}"
        f"{'prec':>7}{'recall':>7}{'found/true':>11}{'s/song':>8}"
    )
    for (part, group, how), songs in sorted(
        table.items(), key=lambda row: (*row[0][:2], -np.mean([v[0] for v in row[1].values()]))
    ):
        values = np.array(list(songs.values()))
        f1, precision, recall = values[:, :3].mean(axis=0)
        print(
            f"{part:<8}{group:<13}{how:<46}{len(songs):>6}{f1:>7.3f}{precision:>7.3f}"
            f"{recall:>7.3f}{values[:, 3].sum() / values[:, 4].sum():>11.2f}"
            f"{values[:, 5].mean():>8.1f}"
        )


if __name__ == "__main__":
    main()
