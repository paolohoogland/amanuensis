import argparse
from pathlib import Path

from amanuensis.adapters.beat_this_tracker import BeatThisTracker
from amanuensis.adapters.demucs_separator import detect_devices
from amanuensis.adapters.muscriptor_transcriber import MuscriptorTranscriber
from amanuensis.bar_grid import bar_grid
from amanuensis.device import resolve_device
from amanuensis.domain.instrument import Instrument
from amanuensis.domain.tuning import DROP_D, STANDARD
from amanuensis.score import Event, Score, write_score

TUNINGS = {"standard": STANDARD, "drop-d": DROP_D}
DURATIONS = {16: "1", 12: "2 {d}", 8: "2", 6: "4 {d}", 4: "4", 3: "8 {d}", 2: "8", 1: "16"}


def tex(title: str, score: Score) -> str:
    strings = " ".join(pitch.name for pitch in score.tuning.strings)
    lines = [
        f'\\title "{title}"',
        f"\\tempo {round(score.tempo)}",
        '\\track "Guitar"',
        "\\staff {tabs}",
        f"\\tuning ({strings})",
        f"\\ts ({score.beats_per_bar} 4)",
    ]
    for index, bar in enumerate(score.bars):
        sync = f"\\sync ({index} 0 {round(bar.start * 1000)}) " if bar.start >= 0 else ""
        lines.append(f"{sync}{' '.join(beat(event) for event in bar.events)} |")
    return "\n".join(lines)


def beat(event: Event) -> str:
    notes = " ".join(
        f"{'-' if event.tied else played.position.fret}.{played.position.string}"
        for played in event.notes
    )
    return f"{f'({notes})' if notes else 'r'}.{DURATIONS[event.slots]}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("song", type=Path)
    parser.add_argument("guitar", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--tuning", choices=TUNINGS, default="standard")
    args = parser.parse_args()

    device = resolve_device(detect_devices())
    grid = bar_grid(BeatThisTracker(device).track(args.song))
    notes = MuscriptorTranscriber(device).transcribe(args.guitar, Instrument.GUITAR, isolated=True)
    score = write_score(notes, grid, TUNINGS[args.tuning])
    args.target.write_text(tex(args.guitar.stem, score))
    print(f"{len(notes)} notes, {len(score.bars)} bars of {score.beats_per_bar}/4")
    print(f"{score.tempo:.0f} bpm, {len(score.unplayable)} notes not playable")


if __name__ == "__main__":
    main()
