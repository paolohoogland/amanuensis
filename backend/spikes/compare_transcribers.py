import argparse
import tempfile
import zipfile
from collections.abc import Callable
from pathlib import Path

import numpy as np
import soundfile as sf
from evaluate_transcription import reference, score
from scipy.signal import butter, resample_poly, sosfilt

from amanuensis.adapters.basic_pitch_transcriber import BasicPitchTranscriber
from amanuensis.adapters.demucs_separator import detect_devices
from amanuensis.adapters.muscriptor_transcriber import MuscriptorTranscriber
from amanuensis.device import resolve_device
from amanuensis.domain.instrument import Instrument
from amanuensis.domain.note import Note

DRIVE = 12.0
Notes = list[tuple[float, float, int]]


def loudness(signal: np.ndarray, db: float = -20.0) -> np.ndarray:
    return np.asarray(signal * 10 ** (db / 20) / (np.sqrt(np.mean(signal**2)) + 1e-9))


def distort(signal: np.ndarray, rate: int) -> np.ndarray:
    band = sosfilt(butter(2, [120, 6000], "band", fs=rate, output="sos"), signal)
    driven = resample_poly(np.tanh(resample_poly(loudness(band) * DRIVE, 4, 1)), 1, 4)
    return loudness(sosfilt(butter(4, [90, 5000], "band", fs=rate, output="sos"), driven))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("guitarset_dir", type=Path)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()

    audio = sorted((args.guitarset_dir / "audio").glob("*_mic.wav"))[: args.limit]
    with zipfile.ZipFile(args.guitarset_dir / "annotation.zip") as annotations:
        truths = {path: reference(annotations, path.stem.removesuffix("_mic")) for path in audio}
    basic_pitch = BasicPitchTranscriber()
    muscriptor = MuscriptorTranscriber(resolve_device(detect_devices()))
    transcribers: dict[str, Callable[[Path], Notes]] = {
        "basic-pitch": lambda path: plain(basic_pitch.transcribe(path, Instrument.GUITAR)),
        "muscriptor": lambda path: plain(
            muscriptor.transcribe(path, Instrument.GUITAR, isolated=False)
        ),
    }

    scores: dict[tuple[str, str, str], list[tuple[float, float, float]]] = {}
    with tempfile.TemporaryDirectory() as folder:
        for path in audio:
            signal, rate = sf.read(path)
            distorted = Path(folder) / path.name
            sf.write(distorted, distort(signal, rate), rate)
            part = "solo" if "_solo_" in path.name else "comp"
            for name, transcribe in transcribers.items():
                for sound, source in (("clean", path), ("distorted", distorted)):
                    result = score(truths[path], transcribe(source), offsets=False)
                    scores.setdefault((sound, part, name), []).append(result)
            print(f"done {path.stem}", flush=True)

    print(f"{len(audio)} excerpts, {sum(len(t) for t in truths.values())} reference notes")
    print(f"{'sound':<11}{'part':<6}{'transcriber':<13}{'F1':>7}{'prec':>7}{'recall':>7}")
    for (sound, part, name), results in sorted(scores.items()):
        f1_precision_recall = np.mean(results, axis=0)[[2, 0, 1]]
        print(
            f"{sound:<11}{part:<6}{name:<13}" + "".join(f"{v:>7.3f}" for v in f1_precision_recall)
        )


def plain(notes: list[Note]) -> Notes:
    return [(note.start, note.end, note.pitch.midi) for note in notes]


if __name__ == "__main__":
    main()
