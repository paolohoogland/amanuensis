import argparse
from pathlib import Path

import numpy as np
import soundfile as sf
from remotezip import RemoteZip
from scipy.signal import resample_poly

URL = "https://huggingface.co/datasets/yongyizang/MSRBench/resolve/v1.1/{}.zip"
PARTS = {"Guitars": "guitar", "Bass": "bass"}
VERSIONS = {"original": 0, "mp3_128": 8, "mp3_64": 6}
RATE = 44100
LOUD_ENOUGH = 0.01


def convert(source: Path, target: Path) -> np.ndarray:
    signal, rate = sf.read(source, always_2d=True, dtype="float32")
    signal = np.asarray(resample_poly(signal, RATE // 300, rate // 300, axis=0))
    target.parent.mkdir(parents=True, exist_ok=True)
    sf.write(target, np.clip(signal, -1, 1), RATE, subtype="PCM_16")
    source.unlink()
    return signal


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("bench", type=Path)
    parser.add_argument("--clips", type=int, default=24)
    args = parser.parse_args()

    downloads = args.bench / "downloads"
    downloads.mkdir(parents=True, exist_ok=True)
    for archive, part in PARTS.items():
        with RemoteZip(URL.format(archive)) as clips:
            names = [name for name in clips.namelist() if name.endswith(".flac")]
            targets = sorted(name for name in names if "/target/" in f"/{name}")
            for name in targets[:: max(1, len(targets) // args.clips)][: args.clips]:
                clip = Path(name).stem
                root = args.bench / "songs"
                truth = root / f"studio_{part}_original" / clip / f"{part}.wav"
                if truth.exists():
                    continue
                signal = convert(Path(clips.extract(name, downloads)), truth)
                if np.sqrt(np.mean(signal**2)) < LOUD_ENOUGH:
                    print(f"almost silent: {part} {clip}")
                for version, number in VERSIONS.items():
                    folder = root / f"studio_{part}_{version}" / clip
                    wanted = f"/mixture/{clip}_DT{number}.flac"
                    mixture = next(n for n in names if f"/{n}".endswith(wanted))
                    convert(Path(clips.extract(mixture, downloads)), folder / "mix.wav")
                    if version != "original":
                        sf.write(folder / f"{part}.wav", signal, RATE, subtype="PCM_16")
                print(f"{part} {clip}", flush=True)


if __name__ == "__main__":
    main()
