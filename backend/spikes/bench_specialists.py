import argparse
import json
import time
from pathlib import Path

import numpy as np
import numpy._core.multiarray as arrays
import soundfile as sf
import torch
from piano_transcription_inference import PianoTranscription, models
from piano_transcription_inference.utilities import RegressionPostProcessor
from scipy.signal import resample_poly

RATE = 16000
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
LEVEL_DB = -20.0
THRESHOLDS = (0.2, 0.3, 0.4, 0.5)
WEIGHTS = {
    "bass": ("filobass_20000_iterations",),
    "guitar": ("guitar-gaps", "guitar-fl"),
}
PLAIN_ARRAYS = [
    np.ndarray,
    np.dtype,
    *{type(np.dtype(kind)) for kind in ("f4", "f8", "i4", "i8", "u1", "bool")},
    (arrays._reconstruct, "numpy.core.multiarray._reconstruct"),
    (arrays.scalar, "numpy.core.multiarray.scalar"),
]


class Specialist(PianoTranscription):
    def __init__(self, weights: Path) -> None:
        self.segment_samples = 10 * RATE
        self.model = models.Regress_onset_offset_frame_velocity_CRNN(
            frames_per_second=100, classes_num=88
        )
        with torch.serialization.safe_globals(PLAIN_ARRAYS):
            state = torch.load(weights, map_location="cpu", weights_only=True)
        self.model.load_state_dict(state["model"])
        self.model.eval().to(DEVICE)

    @torch.inference_mode()
    def activations(self, audio: np.ndarray) -> dict[str, np.ndarray]:
        rest = -len(audio) % self.segment_samples
        segments = self.enframe(np.pad(audio, (0, rest))[None], self.segment_samples)
        parts = [self.model(torch.from_numpy(piece[None]).float().to(DEVICE)) for piece in segments]
        return {
            name: self.deframe(np.concatenate([part[name].cpu().numpy() for part in parts]))
            for name in parts[0]
        }


def notes_from(heard: dict[str, np.ndarray], threshold: float) -> list[tuple[float, float, int]]:
    reader = RegressionPostProcessor(
        100,
        classes_num=88,
        onset_threshold=threshold,
        offset_threshold=0.3,
        frame_threshold=0.1,
        pedal_offset_threshold=0.2,
    )
    events, _ = reader.output_dict_to_midi_events(dict(heard))
    return [
        (
            float(event["onset_time"]),
            float(max(event["offset_time"], event["onset_time"] + 0.01)),
            int(event["midi_note"]),
        )
        for event in events
    ]


def load(path: Path) -> np.ndarray:
    signal, rate = sf.read(path, dtype="float32", always_2d=True)
    mono = np.asarray(resample_poly(signal.mean(axis=1), 160, 441)) if rate == 44100 else signal
    return mono * 10 ** (LEVEL_DB / 20) / (np.sqrt(np.mean(mono**2)) + 1e-9)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("bench", type=Path)
    parser.add_argument("--sources", nargs="+", required=True)
    parser.add_argument("--sets", nargs="+", default=["band", "real_guitar"])
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()

    torch.set_num_threads(3)
    for part, names in WEIGHTS.items():
        for name in names:
            listener = Specialist(args.bench / "weights" / f"riley_{name}.pth")
            for source in args.sources:
                for group in args.sets:
                    for song in sorted((args.bench / "songs" / group).iterdir())[: args.limit]:
                        stem = args.bench / "stems" / source / group / song.name / f"{part}.wav"
                        audio = {"truth": song / f"{part}.wav", "mix": song / "mix.wav"}.get(
                            source, stem
                        )
                        first = f"{name} {THRESHOLDS[0]}"
                        known = args.bench / "notes" / first / source / group / song.name
                        if not audio.exists() or (known / f"{part}.json").exists():
                            continue
                        started = time.perf_counter()
                        heard = listener.activations(load(audio))
                        spent = round(time.perf_counter() - started, 1)
                        for threshold in THRESHOLDS:
                            target = (
                                args.bench
                                / "notes"
                                / f"{name} {threshold}"
                                / source
                                / group
                                / song.name
                                / f"{part}.json"
                            )
                            target.parent.mkdir(parents=True, exist_ok=True)
                            notes = notes_from(heard, threshold)
                            target.write_text(json.dumps({"seconds": spent, "notes": notes}))
    print("done specialists", *args.sources)


if __name__ == "__main__":
    main()
