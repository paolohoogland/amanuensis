import argparse
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
from roformer import RoformerSeparator

from amanuensis.adapters.demucs_separator import detect_devices
from amanuensis.device import resolve_device

RATE = 44100
PARTS = ("guitar", "bass")
Separate = Callable[[np.ndarray], dict[str, np.ndarray]]


def demucs(model: str, device: str, shifts: int = 1) -> Separate:
    from demucs.api import Separator

    separator = Separator(model=model, device=device, shifts=shifts)

    def separate(mix: np.ndarray) -> dict[str, np.ndarray]:
        _, stems = separator.separate_tensor(torch.from_numpy(mix.T.copy()), RATE)
        return {name: stem.cpu().numpy().T for name, stem in stems.items()}

    return separate


def roformer(weights: Path, name: str, device: str, overlap: int = 2) -> Separate:
    separator = RoformerSeparator(
        weights / f"{name}.ckpt", weights / f"{name}.yaml", device, overlap, half=device != "cpu"
    )
    return lambda mix: {k.lower(): stem for k, stem in separator.separate(mix).items()}


def models(weights: Path, device: str) -> dict[str, Callable[[], Separate]]:
    def denoised() -> Separate:
        clean = roformer(weights, "denoise", device)
        split = roformer(weights, "BS-Rofo-SW-Fixed", device)
        return lambda mix: split(clean(mix)["dry"])

    return {
        "htdemucs_6s": lambda: demucs("htdemucs_6s", device),
        "htdemucs_6s_shifts4": lambda: demucs("htdemucs_6s", device, shifts=4),
        "htdemucs_ft": lambda: demucs("htdemucs_ft", device),
        "sw": lambda: roformer(weights, "BS-Rofo-SW-Fixed", device),
        "sw_overlap4": lambda: roformer(weights, "BS-Rofo-SW-Fixed", device, overlap=4),
        "becruily_guitar": lambda: roformer(weights, "becruily_guitar", device),
        "denoise_sw": denoised,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("bench", type=Path)
    parser.add_argument("model")
    parser.add_argument("sets", nargs="+")
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()

    device = str(resolve_device(detect_devices()))
    separate = models(args.bench / "weights", device)[args.model]()
    music = spent = 0.0
    for group in args.sets:
        for song in sorted((args.bench / "songs" / group).iterdir())[: args.limit]:
            target = args.bench / "stems" / args.model / group / song.name
            if target.exists():
                continue
            mix, rate = sf.read(song / "mix.wav", dtype="float32", always_2d=True)
            assert rate == RATE
            started = time.perf_counter()
            stems = separate(mix)
            spent += time.perf_counter() - started
            music += len(mix) / RATE
            target.mkdir(parents=True)
            for part in PARTS:
                if part in stems:
                    sf.write(target / f"{part}.wav", stems[part], RATE, subtype="FLOAT")
    if music:
        print(
            f"{args.model} on {device}: {music:.0f} s of music in {spent:.0f} s, "
            f"{spent / music:.2f} s per second"
        )


if __name__ == "__main__":
    main()
