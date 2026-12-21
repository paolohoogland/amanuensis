import argparse
import json
import warnings
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import mir_eval
import numpy as np
from beat_this.inference import File2Beats
from evaluate_transcription import reference

from amanuensis.adapters.demucs_separator import detect_devices
from amanuensis.adapters.muscriptor_transcriber import MuscriptorTranscriber
from amanuensis.device import resolve_device
from amanuensis.domain.instrument import Instrument
from amanuensis.domain.pitch import Pitch

GRIDS = {
    "16ths": (0.0, 1 / 4, 1 / 2, 3 / 4),
    "16ths+triplets": (0.0, 1 / 4, 1 / 3, 1 / 2, 2 / 3, 3 / 4),
}
BEAT_WINDOW = 0.07
NOTE_WINDOW = 0.05
Notes = list[tuple[float, float, int]]
Slot = tuple[int, int]


@dataclass
class Excerpt:
    name: str
    duration: float
    tempo: float
    beats: np.ndarray
    downbeats: np.ndarray
    notes: Notes

    @property
    def groups(self) -> tuple[str, str, str]:
        _, piece, part = self.name.split("_")
        return part, piece.split("-")[0].rstrip("0123456789"), "all"


@dataclass
class Scores:
    values: dict[str, list[float]] = field(default_factory=dict)

    def add(self, metric: str, value: float) -> None:
        self.values.setdefault(metric, []).append(value)

    def mean(self, metric: str) -> float:
        return float(np.mean(self.values.get(metric, [np.nan])))


def load(annotations: zipfile.ZipFile, name: str) -> Excerpt:
    document = json.loads(annotations.read(f"{name}.jams"))
    found = {a["namespace"]: a for a in document["annotations"]}
    events = found["beat_position"]["data"]
    return Excerpt(
        name=name,
        duration=document["file_metadata"]["duration"],
        tempo=found["tempo"]["data"][0]["value"],
        beats=np.array([event["time"] for event in events]),
        downbeats=np.array([e["time"] for e in events if e["value"]["position"] == 1]),
        notes=reference(annotations, name),
    )


def extend(beats: np.ndarray, end: float) -> np.ndarray:
    step = float(np.median(np.diff(beats)))
    before = np.arange(beats[0] - step, -2 * step, -step)[::-1]
    after = np.arange(beats[-1] + step, end + 2 * step, step)
    return np.concatenate([before, beats, after])


def slot(beats: np.ndarray, onset: float, grid: tuple[float, ...]) -> tuple[Slot, float]:
    beat = int(np.clip(np.searchsorted(beats, onset, side="right") - 1, 0, len(beats) - 2))
    length = beats[beat + 1] - beats[beat]
    fraction = (onset - beats[beat]) / length
    points = np.array([*grid, 1.0])
    index = int(np.abs(points - fraction).argmin())
    distance = abs(fraction - points[index]) * length
    return ((beat + 1, 0) if index == len(grid) else (beat, index)), distance


def align(estimated: np.ndarray, truth: np.ndarray) -> np.ndarray:
    nearest = np.abs(estimated[:, None] - truth[None, :]).argmin(axis=1)
    close = np.abs(truth[nearest] - estimated) <= BEAT_WINDOW
    return np.where(close, nearest, -1)


def tempo_class(estimated: float, truth: float) -> str:
    ratio = estimated / truth
    for name, target in (("ok", 1.0), ("double", 2.0), ("half", 0.5)):
        if abs(ratio / target - 1) < 0.04:
            return name
    return "other"


def matches(truth: Notes, guess: Notes) -> list[tuple[int, int]]:
    def arrays(notes: Notes) -> tuple[np.ndarray, np.ndarray]:
        intervals = np.array([[start, end] for start, end, _ in notes]).reshape(-1, 2)
        return intervals, np.array([Pitch(midi).frequency for _, _, midi in notes])

    return list(
        mir_eval.transcription.match_notes(
            *arrays(truth), *arrays(guess), onset_tolerance=NOTE_WINDOW, offset_ratio=None
        )
    )


def evaluate(
    excerpt: Excerpt, detected: tuple[np.ndarray, np.ndarray], guess: Notes | None, lag: float
) -> dict[str, float]:
    beats, downbeats = detected
    result = {
        "beat F": mir_eval.beat.f_measure(excerpt.beats, beats, BEAT_WINDOW),
        "downbeat F": mir_eval.beat.f_measure(excerpt.downbeats, downbeats, BEAT_WINDOW),
    }
    kind = tempo_class(60 / float(np.median(np.diff(beats))), excerpt.tempo)
    for name in ("ok", "double", "half", "other"):
        result[f"tempo {name}"] = float(kind == name)

    true_grid = extend(excerpt.beats, excerpt.duration)
    our_grid = extend(beats, excerpt.duration)
    mapping = align(our_grid, true_grid)
    onsets = [start for start, _, _ in excerpt.notes]
    for grid_name, grid in GRIDS.items():
        truth = [slot(true_grid, onset, grid) for onset in onsets]
        result[f"ms off {grid_name}"] = 1000 * float(np.median([d for _, d in truth]))

        def right(onset: float, expected: Slot, grid: tuple[float, ...] = grid) -> bool:
            (beat, point), _ = slot(our_grid, onset, grid)
            return bool(mapping[beat] == expected[0] and point == expected[1])

        hits = [right(onset, expected) for onset, (expected, _) in zip(onsets, truth, strict=True)]
        result[f"slots {grid_name}"] = float(np.mean(hits))
        if guess is not None:
            pairs = matches(excerpt.notes, guess)
            found = [right(guess[j][0] - lag, truth[i][0]) for i, j in pairs]
            result[f"found {grid_name}"] = float(np.mean(found)) if found else 0.0
            result[f"overall {grid_name}"] = sum(found) / len(onsets)
    return result


def transcriptions(paths: list[Path], cache: Path) -> dict[str, Notes]:
    stored: dict[str, Notes] = json.loads(cache.read_text()) if cache.exists() else {}
    missing = [path for path in paths if path.stem not in stored]
    if missing:
        muscriptor = MuscriptorTranscriber(resolve_device(detect_devices()))
        for path in missing:
            notes = muscriptor.transcribe(path, Instrument.GUITAR, isolated=True)
            stored[path.stem] = [(n.start, n.end, n.pitch.midi) for n in notes]
            cache.write_text(json.dumps(stored))
            print(f"transcribed {path.stem}", flush=True)
    return {path.stem.removesuffix("_mic"): stored[path.stem] for path in paths}


def median_lag(excerpts: list[Excerpt], guesses: dict[str, Notes]) -> float:
    lags = [
        guesses[e.name][j][0] - e.notes[i][0]
        for e in excerpts
        for i, j in matches(e.notes, guesses[e.name])
    ]
    return float(np.median(lags))


def table(title: str, metrics: list[str], groups: dict[str, Scores]) -> None:
    print(f"\n{title}")
    print(f"{'':<7}" + "".join(f"{metric:>22}" for metric in metrics))
    for group, scores in groups.items():
        print(f"{group:<7}" + "".join(f"{scores.mean(metric):>22.3f}" for metric in metrics))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("guitarset_dir", type=Path)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--muscriptor", action="store_true")
    args = parser.parse_args()
    warnings.filterwarnings("ignore", module="mir_eval")

    paths = sorted((args.guitarset_dir / "audio").glob("*_mic.wav"))[: args.limit]
    with zipfile.ZipFile(args.guitarset_dir / "annotation.zip") as annotations:
        excerpts = [load(annotations, path.stem.removesuffix("_mic")) for path in paths]
    tracker = File2Beats(device=str(resolve_device(detect_devices())))
    detected: dict[str, tuple[np.ndarray, np.ndarray]] = {
        excerpt.name: tuple(np.asarray(t) for t in tracker(str(path)))  # type: ignore[misc]
        for excerpt, path in zip(excerpts, paths, strict=True)
    }
    guesses = (
        transcriptions(paths, args.guitarset_dir / "muscriptor_isolated.json")
        if args.muscriptor
        else {}
    )
    lag = median_lag(excerpts, guesses) if guesses else 0.0

    def run(shift: float) -> dict[str, Scores]:
        groups: dict[str, Scores] = {}
        for excerpt in excerpts:
            values = evaluate(excerpt, detected[excerpt.name], guesses.get(excerpt.name), shift)
            for group in excerpt.groups:
                for metric, value in values.items():
                    groups.setdefault(group, Scores()).add(metric, value)
        return dict(sorted(groups.items(), key=lambda item: item[0] == "all"))

    groups = run(0.0)
    print(f"{len(excerpts)} excerpts, {sum(len(e.notes) for e in excerpts)} notes")
    table("beats", ["beat F", "downbeat F", "tempo ok", "tempo double", "tempo half"], groups)
    metrics = [f"{kind} {grid}" for kind in ("ms off", "slots") for grid in GRIDS]
    table("true onsets", metrics, groups)
    if guesses:
        print(f"\nmuscriptor median lag {lag * 1000:.1f} ms")
        metrics = [f"{kind} {grid}" for kind in ("found", "overall") for grid in GRIDS]
        table("muscriptor onsets, raw", metrics, groups)
        table("muscriptor onsets, lag removed", metrics, run(lag))


if __name__ == "__main__":
    main()
