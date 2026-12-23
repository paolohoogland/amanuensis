import json
import zipfile

import mir_eval
import numpy as np

from amanuensis.domain.pitch import Pitch


def reference(annotations: zipfile.ZipFile, excerpt: str) -> list[tuple[float, float, int]]:
    document = json.loads(annotations.read(f"{excerpt}.jams"))
    return sorted(
        (note["time"], note["time"] + note["duration"], round(note["value"]))
        for annotation in document["annotations"]
        if annotation["namespace"] == "note_midi"
        for note in annotation["data"]
    )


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
