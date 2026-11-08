import argparse
import itertools
import json
import zipfile
from dataclasses import dataclass
from pathlib import Path

import mir_eval
import numpy as np
from basic_pitch import ICASSP_2022_MODEL_PATH
from basic_pitch.inference import Model, run_inference
from basic_pitch.note_creation import model_output_to_notes

from amanuensis.domain.instrument import Instrument
from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch
from amanuensis.domain.retriggers import merge_retriggers

ONSETS = (0.5, 0.6, 0.7)
FRAMES = (0.3, 0.4, 0.5)
MELODIA = (True, False)
MERGE = (False, True)


@dataclass(frozen=True)
class Config:
    onset: float
    frame: float
    melodia: bool
    merge: bool

    def __str__(self) -> str:
        flags = ("melodia " if self.melodia else "") + ("merge" if self.merge else "")
        return f"onset {self.onset} frame {self.frame} {flags}"


def reference(annotations: zipfile.ZipFile, excerpt: str) -> list[tuple[float, float, int]]:
    document = json.loads(annotations.read(f"{excerpt}.jams"))
    return sorted(
        (note["time"], note["time"] + note["duration"], round(note["value"]))
        for annotation in document["annotations"]
        if annotation["namespace"] == "note_midi"
        for note in annotation["data"]
    )


def estimate(output: dict[str, np.ndarray], config: Config) -> list[tuple[float, float, int]]:
    _, events = model_output_to_notes(
        output,
        onset_thresh=config.onset,
        frame_thresh=config.frame,
        min_freq=Instrument.GUITAR.lowest.frequency,
        max_freq=Instrument.GUITAR.highest.frequency,
        melodia_trick=config.melodia,
    )
    notes = sorted(Note(float(s), float(e), Pitch(int(p)), float(a)) for s, e, p, a, _ in events)
    if config.merge:
        notes = merge_retriggers(notes)
    return [(note.start, note.end, note.pitch.midi) for note in notes]


def score(
    truth: list[tuple[float, float, int]], guess: list[tuple[float, float, int]], offsets: bool
) -> tuple[float, float, float]:
    def arrays(notes: list[tuple[float, float, int]]) -> tuple[np.ndarray, np.ndarray]:
        intervals = np.array([[start, end] for start, end, _ in notes]).reshape(-1, 2)
        pitches = np.array([Pitch(midi).frequency for _, _, midi in notes])
        return intervals, pitches

    precision, recall, f1, _ = mir_eval.transcription.precision_recall_f1_overlap(
        *arrays(truth), *arrays(guess), offset_ratio=0.2 if offsets else None
    )
    return precision, recall, f1


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("guitarset_dir", type=Path)
    args = parser.parse_args()

    model = Model(ICASSP_2022_MODEL_PATH)
    audio = sorted((args.guitarset_dir / "audio").glob("*_mic.wav"))
    with zipfile.ZipFile(args.guitarset_dir / "annotation.zip") as annotations:
        truths = {path: reference(annotations, path.stem.removesuffix("_mic")) for path in audio}
    outputs = {path: run_inference(path, model) for path in audio}

    configs = [Config(*values) for values in itertools.product(ONSETS, FRAMES, MELODIA, MERGE)]
    rows = []
    for config in configs:
        onset_scores, offset_scores = [], []
        for path in audio:
            guess = estimate(outputs[path], config)
            onset_scores.append(score(truths[path], guess, offsets=False))
            offset_scores.append(score(truths[path], guess, offsets=True))
        p, r, f = np.mean(onset_scores, axis=0)
        rows.append((f, p, r, np.mean(offset_scores, axis=0)[2], config))

    print(f"{len(audio)} excerpts, {sum(len(t) for t in truths.values())} reference notes")
    print(f"{'config':<36}{'F1':>7}{'prec':>7}{'recall':>7}{'F1+off':>8}")
    current = Config(0.5, 0.3, True, True)
    for f, p, r, f_off, config in sorted(rows, key=lambda row: -row[0]):
        marker = "  <- app today" if config == current else ""
        print(f"{config!s:<36}{f:>7.3f}{p:>7.3f}{r:>7.3f}{f_off:>8.3f}{marker}")


if __name__ == "__main__":
    main()
