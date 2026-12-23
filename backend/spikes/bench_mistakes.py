import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

ONSET = 0.05
OCTAVES = (12, 24)
KINDS = ("right", "struck again", "octave", "twice", "other")
Played = tuple[float, float, int]


def sort_out(truth: list[Played], heard: list[Played]) -> Counter[str]:
    kinds: Counter[str] = Counter()
    matched: set[int] = set()
    earlier: list[Played] = []
    for start, end, pitch in sorted(heard):
        twice = any(pitch == p and abs(start - s) < ONSET for s, _, p in earlier[-12:])
        earlier.append((start, end, pitch))
        match = next(
            (
                index
                for index, (s, _, p) in enumerate(truth)
                if p == pitch and abs(s - start) <= ONSET and index not in matched
            ),
            None,
        )
        sounding = [p for s, e, p in truth if s - ONSET <= start < e]
        if match is not None:
            matched.add(match)
            kinds["right"] += 1
        elif twice:
            kinds["twice"] += 1
        elif pitch in sounding:
            kinds["struck again"] += 1
        elif any(abs(pitch - p) in OCTAVES for p in sounding):
            kinds["octave"] += 1
        else:
            kinds["other"] += 1
    return kinds


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("bench", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--only", nargs="+", help="parts of transcriber names to print")
    args = parser.parse_args()

    totals: dict[tuple[str, str, str], Counter[str]] = defaultdict(Counter)
    for path in sorted((args.bench / "notes").glob("*/*/*/*/*.json")):
        how, source, group, song = path.parts[-5:-1]
        answers = args.bench / "songs" / group / song / "notes.json"
        if not answers.exists():
            continue
        truths = json.loads(answers.read_text())
        truth, heard = truths[path.stem], json.loads(path.read_text())["notes"]
        row = totals[(path.stem, group, f"{how} | {source}")]
        row.update(sort_out(truth, heard))
        row.update({"songs": 1, "played": len(truth)})
    with args.out.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(("part", "set", "how", "songs", "played", *KINDS))
        for key, row in sorted(totals.items()):
            writer.writerow((*key, row["songs"], row["played"], *(row[k] for k in KINDS)))
    print(f"{'extra notes per 100 played':<67}" + "".join(f"{kind:>14}" for kind in KINDS))
    for (part, group, how), row in sorted(totals.items()):
        if args.only and not any(name in how for name in args.only):
            continue
        rates = (100 * row[kind] / row["played"] for kind in KINDS)
        print(
            f"{part:<8}{group:<13}{how:<40}{row['songs']:>6}"
            + "".join(f"{rate:>14.1f}" for rate in rates)
        )


if __name__ == "__main__":
    main()
