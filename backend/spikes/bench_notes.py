import argparse
import json
import tempfile
import time
from pathlib import Path

import numpy as np
from muscriptor import NoteEndEvent, TranscriptionModel

from amanuensis.adapters.demucs_separator import detect_devices
from amanuensis.adapters.muscriptor_transcriber import AMPLITUDE, INSTRUMENTS, SHORTEST_NOTE
from amanuensis.audio_io import read_wav
from amanuensis.device import resolve_device
from amanuensis.domain.instrument import Instrument
from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch
from amanuensis.note_filters import audible_notes, merge_unisons

KINDS = {"guitar": Instrument.GUITAR, "bass": Instrument.BASS}


def names_of(part: str) -> list[str]:
    return [name for name, owner in INSTRUMENTS.items() if owner is KINDS[part]]


def listen(model: TranscriptionModel, audio: Path, hint: list[str] | None) -> list[NoteEndEvent]:
    events = model.transcribe(audio, instruments=hint)
    return [event for event in events if isinstance(event, NoteEndEvent)]


def notes_for(part: str, events: list[NoteEndEvent]) -> list[Note]:
    allowed = names_of(part)
    notes = []
    for event in events:
        if event.start_event.instrument in allowed:
            start = event.start_event.start_time
            end = max(event.end_time, start + SHORTEST_NOTE)
            notes.append(Note(start, end, Pitch(event.start_event.pitch), AMPLITUDE))
    return merge_unisons(notes)


def as_wav(source: Path, folder: Path) -> Path:
    import soundfile as sf

    signal, rate = sf.read(source, dtype="float32", always_2d=True)
    target = folder / "listen.wav"
    sf.write(target, np.clip(signal, -1, 1), rate, subtype="PCM_16")
    return target


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("bench", type=Path)
    parser.add_argument("--source", required=True, help="mix, truth, or a separation model")
    parser.add_argument("--hint", action="store_true")
    parser.add_argument("--size", default="medium")
    parser.add_argument("--sets", nargs="+", default=["band", "real_guitar"])
    parser.add_argument("--parts", nargs="+", default=["bass", "guitar"])
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()

    device = str(resolve_device(detect_devices()))
    halved = args.bench / "weights" / f"muscriptor-{args.size}" / "model.safetensors"
    model = TranscriptionModel.load_model(
        weights_path=halved if halved.exists() else args.size, device=device
    )
    how = f"muscriptor-{args.size}{' hinted' if args.hint else ''}"
    results = args.bench / "notes" / how / args.source
    with tempfile.TemporaryDirectory() as folder:
        for group in args.sets:
            for song in sorted((args.bench / "songs" / group).iterdir())[: args.limit]:
                heard: list[NoteEndEvent] | None = None
                for part in args.parts:
                    target = results / group / song.name / f"{part}.json"
                    stem = args.bench / "stems" / args.source / group / song.name / f"{part}.wav"
                    source = {"mix": song / "mix.wav", "truth": song / f"{part}.wav"}.get(
                        args.source, stem
                    )
                    if target.exists() or not source.exists():
                        continue
                    started = time.perf_counter()
                    audio = as_wav(source, Path(folder))
                    if heard is None or args.hint or args.source != "mix":
                        heard = listen(model, audio, names_of(part) if args.hint else None)
                    notes = notes_for(part, heard)
                    if args.source != "mix":
                        rate, signal = read_wav(audio)
                        notes = audible_notes(notes, signal, rate)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text(
                        json.dumps(
                            {
                                "seconds": round(time.perf_counter() - started, 1),
                                "notes": [
                                    (note.start, note.end, note.pitch.midi) for note in notes
                                ],
                            }
                        )
                    )
    print(f"done {how} {args.source}")


if __name__ == "__main__":
    main()
