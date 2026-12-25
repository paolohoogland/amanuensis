import argparse
import tempfile
import zipfile
from pathlib import Path

import numpy as np
import soundfile as sf
from assign_guitars import pan_clusters
from note_scores import reference, score
from scipy.signal import fftconvolve

from amanuensis.adapters.demucs_separator import detect_devices
from amanuensis.adapters.muscriptor_transcriber import MuscriptorTranscriber
from amanuensis.device import resolve_device
from amanuensis.domain.instrument import Instrument
from amanuensis.guitar_split import split_by_panning
from amanuensis.panning import pan_direction, stereo_spectrum

PANS = (-0.33, 0.43)
SECONDS = 20
LEAD_IN = 4
LEAD_DB = -5.0
ROOM_DB = -19.0
SHARPNESS = 8.0


def place(signal: np.ndarray, pan: float, rate: int, noise: np.random.Generator) -> np.ndarray:
    length = int(0.25 * rate)
    tail = np.exp(-np.arange(length) / (0.05 * rate))
    room = np.stack(
        [fftconvolve(signal, noise.standard_normal(length) * tail)[: len(signal)] for _ in "lr"],
        axis=1,
    )
    room *= np.sqrt(np.mean(signal**2) / np.mean(room**2)) * 10 ** (ROOM_DB / 20) / np.sqrt(2)
    return np.outer(signal, pan_direction(pan)) + room


def pan_mask(signal: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    spectrum = stereo_spectrum(signal, rate)
    energy, pan = spectrum.energy(), spectrum.pan()
    loud = energy > np.quantile(energy, 0.5)
    low, high = pan_clusters(pan[loud], energy[loud])
    mask = 1 / (1 + np.exp(SHARPNESS * (pan - (low + high) / 2)))
    return spectrum.rebuild(mask), spectrum.rebuild(1 - mask)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("guitarset_dir", type=Path)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()

    pieces = sorted(
        path.name.removesuffix("_comp_mic.wav")
        for path in (args.guitarset_dir / "audio").glob("*_comp_mic.wav")
    )[: args.limit]
    transcriber = MuscriptorTranscriber(resolve_device(detect_devices()))
    noise = np.random.default_rng(0)
    scores: dict[str, list[list[tuple[float, float, float]]]] = {}
    with (
        zipfile.ZipFile(args.guitarset_dir / "annotation.zip") as annotations,
        tempfile.TemporaryDirectory() as folder,
    ):
        for piece in pieces:
            rhythm, lead = (
                sf.read(args.guitarset_dir / "audio" / f"{piece}_{part}_mic.wav")[0]
                for part in ("comp", "solo")
            )
            rate = sf.info(args.guitarset_dir / "audio" / f"{piece}_comp_mic.wav").samplerate
            rhythm, lead = rhythm[: SECONDS * rate], lead[: SECONDS * rate].copy()
            lead[: LEAD_IN * rate] = 0
            lead *= np.sqrt(np.mean(rhythm**2) / np.mean(lead**2)) * 10 ** (LEAD_DB / 20)
            mix = place(rhythm, PANS[0], rate, noise) + place(lead, PANS[1], rate, noise)
            truths = (
                [n for n in reference(annotations, f"{piece}_comp") if n[0] < SECONDS - 0.1],
                [
                    n
                    for n in reference(annotations, f"{piece}_solo")
                    if LEAD_IN <= n[0] < SECONDS - 0.1
                ],
            )
            unmixed = split_by_panning(mix, rate)
            assert unmixed is not None
            variants = {
                "pan mask (before)": (pan_mask(mix, rate), False),
                "unmix": (unmixed, False),
                "unmix + guitar hint (app)": (unmixed, True),
            }
            for name, (parts, isolated) in variants.items():
                results = []
                for index, (part, truth) in enumerate(zip(parts, truths, strict=True)):
                    path = Path(folder) / f"{piece}_{name}_{index}.wav"
                    sf.write(path, part, rate)
                    notes = transcriber.transcribe(path, Instrument.GUITAR, isolated=isolated)
                    guess = [(n.start, n.end, n.pitch.midi) for n in notes]
                    results.append(score(truth, guess, offsets=False))
                scores.setdefault(name, []).append(results)
            print(f"done {piece}", flush=True)

    print(f"{len(pieces)} pairs, rhythm at pan {PANS[0]}, lead at pan {PANS[1]}")
    print(f"{'split':<26}{'guitar 1 F1':>12}{'guitar 2 F1':>12}{'g2 prec':>9}{'g2 recall':>10}")
    for name, results in scores.items():
        (_, _, first), (precision, recall, second) = np.mean(results, axis=0)
        print(f"{name:<26}{first:>12.3f}{second:>12.3f}{precision:>9.3f}{recall:>10.3f}")


if __name__ == "__main__":
    main()
