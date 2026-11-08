import argparse
import zipfile
from collections import defaultdict
from pathlib import Path

from remotezip import RemoteZip

AUDIO_URL = "https://zenodo.org/records/3371780/files/audio_mono-mic.zip?download=1"


def subset(annotations: list[str]) -> list[str]:
    groups: dict[tuple[str, str, str], list[str]] = defaultdict(list)
    for name in annotations:
        stem = Path(name).stem
        player, piece, part = stem.split("_")
        style = piece.split("-")[0]
        if style.endswith("1"):
            groups[(player, style, part)].append(stem)
    return sorted(min(stems) for stems in groups.values())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("guitarset_dir", type=Path)
    args = parser.parse_args()

    with zipfile.ZipFile(args.guitarset_dir / "annotation.zip") as annotations:
        excerpts = subset([n for n in annotations.namelist() if n.endswith(".jams")])

    target = args.guitarset_dir / "audio"
    target.mkdir(exist_ok=True)
    with RemoteZip(AUDIO_URL) as audio:
        members = {Path(name).name: name for name in audio.namelist()}
        for excerpt in excerpts:
            name = f"{excerpt}_mic.wav"
            if not (target / name).exists():
                (target / name).write_bytes(audio.read(members[name]))
    print(f"{len(excerpts)} excerpts in {target}")


if __name__ == "__main__":
    main()
