import argparse
import json
import zipfile
from pathlib import Path

import numpy as np
import pretty_midi
import soundfile as sf
import yaml
from note_scores import reference
from scipy.signal import butter, resample_poly, sosfilt

from amanuensis.guitars.panning import pan_direction

RATE = 44100
SECONDS = 30
PARTS = {"Guitar": "guitar", "Bass": "bass"}
CENTRED = {"Bass", "Drums"}
WIDEST_PAN = 0.35
DRIVE = 12.0
WRITTEN_TOO_HIGH = {"bass": 12, "guitar": 0}
Notes = list[tuple[float, float, int]]


def loudness(signal: np.ndarray, db: float = -20.0) -> np.ndarray:
    return np.asarray(signal * 10 ** (db / 20) / (np.sqrt(np.mean(signal**2)) + 1e-9))


def distort(signal: np.ndarray, rate: int) -> np.ndarray:
    band = sosfilt(butter(2, [120, 6000], "band", fs=rate, output="sos"), signal)
    driven = resample_poly(np.tanh(resample_poly(loudness(band) * DRIVE, 4, 1)), 1, 4)
    return loudness(sosfilt(butter(4, [90, 5000], "band", fs=rate, output="sos"), driven))


def load_stems(track: Path) -> dict[str, tuple[str, np.ndarray]]:
    described = yaml.safe_load((track / "metadata.yaml").read_text())["stems"]
    stems = {}
    for name, stem in described.items():
        path = track / "stems" / f"{name}.wav"
        if path.exists():
            signal, rate = sf.read(path, dtype="float32")
            assert signal.ndim == 1
            stems[name] = (stem["inst_class"], np.asarray(resample_poly(signal, RATE, rate)))
    return stems


def notes_of(track: Path, names: list[str]) -> Notes:
    notes = []
    for name in names:
        for instrument in pretty_midi.PrettyMIDI(str(track / "MIDI" / f"{name}.mid")).instruments:
            notes += [(note.start, note.end, note.pitch) for note in instrument.notes]
    return sorted(notes)


def busiest(parts: list[Notes], length: float) -> float:
    starts = np.arange(0, max(length - SECONDS, 1), 5)
    counts = [
        min(sum(start <= note[0] < start + SECONDS for note in notes) for notes in parts)
        for start in starts
    ]
    return float(starts[int(np.argmax(counts))])


def excerpt(notes: Notes, start: float) -> Notes:
    return [
        (max(s - start, 0), min(e - start, SECONDS), pitch)
        for s, e, pitch in notes
        if start <= s < start + SECONDS - 0.1
    ]


def write_song(folder: Path, parts: dict[str, np.ndarray], notes: dict[str, Notes]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    mix = np.sum(list(parts.values()), axis=0)
    gain = 0.9 / max(np.abs(mix).max(), 1e-6)
    for name, signal in {**parts, "mix": mix}.items():
        sf.write(folder / f"{name}.wav", signal * gain, RATE, subtype="PCM_16")
    (folder / "notes.json").write_text(json.dumps(notes))


def band_song(track: Path, target: Path, seed: int) -> tuple[dict[str, np.ndarray], Notes] | None:
    stems = load_stems(track)
    names = {kind: [n for n, (c, _) in stems.items() if c == kind] for kind in PARTS}
    notes = {
        PARTS[kind]: [
            (start, end, pitch - WRITTEN_TOO_HIGH[PARTS[kind]])
            for start, end, pitch in notes_of(track, found)
        ]
        for kind, found in names.items()
    }
    length = min(len(signal) for _, signal in stems.values()) / RATE
    if length < SECONDS or min(len(played) for played in notes.values()) == 0:
        return None
    start = busiest(list(notes.values()), length)
    notes = {part: excerpt(played, start) for part, played in notes.items()}
    if min(len(played) for played in notes.values()) < 20:
        return None
    first = int(start * RATE)
    random = np.random.default_rng(seed)
    parts = {name: np.zeros((SECONDS * RATE, 2), np.float32) for name in ("guitar", "bass", "rest")}
    for kind, signal in stems.values():
        pan = 0.0 if kind in CENTRED else random.uniform(-WIDEST_PAN, WIDEST_PAN)
        piece = signal[first : first + SECONDS * RATE]
        parts[PARTS.get(kind, "rest")] += np.outer(piece, pan_direction(pan)).astype(np.float32)
    if min(np.sqrt(np.mean(part**2)) for part in parts.values()) < 1e-3:
        return None
    write_song(target / "band" / track.name, parts, notes)
    return parts, notes["bass"]


def real_guitar(source: Path, piece: str, driven: bool) -> tuple[np.ndarray, Notes]:
    signal, rate = sf.read(source / "audio" / f"{piece}_mic.wav")
    signal = resample_poly(signal, RATE, rate) if rate != RATE else signal
    signal = distort(signal, RATE) if driven else signal
    with zipfile.ZipFile(source / "annotation.zip") as annotations:
        notes = reference(annotations, piece)
    return signal[: SECONDS * RATE], [note for note in notes if note[0] < SECONDS - 0.1]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("bench", type=Path)
    parser.add_argument("guitarset", type=Path)
    args = parser.parse_args()

    songs = args.bench / "songs"
    pieces = sorted(p.stem.removesuffix("_mic") for p in (args.guitarset / "audio").glob("*.wav"))
    pieces = pieces[:: max(1, len(pieces) // 20)]
    made = 0
    for seed, track in enumerate(sorted((args.bench / "babyslakh").rglob("Track*"))):
        if not (track / "metadata.yaml").exists():
            continue
        built = band_song(track, songs, seed)
        if built is None:
            print(f"skipped {track.name}")
            continue
        parts, bass_notes = built
        if made < len(pieces):
            driven = made % 2 == 1
            guitar, notes = real_guitar(args.guitarset, pieces[made], driven)
            level = np.sqrt(np.mean(parts["guitar"] ** 2) * 2)
            guitar = guitar * level / np.sqrt(np.mean(guitar**2))
            placed = np.zeros_like(parts["guitar"])
            placed[: len(guitar)] = np.outer(guitar, pan_direction(-0.2 if made % 4 < 2 else 0.2))
            name = f"{track.name}_{pieces[made]}_{'amp' if driven else 'clean'}"
            write_song(
                songs / "real_guitar" / name,
                {**parts, "guitar": placed},
                {"guitar": notes, "bass": bass_notes},
            )
        made += 1
    print(f"{made} band songs, {min(made, len(pieces))} with a real guitar")


if __name__ == "__main__":
    main()
