import argparse
from pathlib import Path

import pretty_midi

from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch
from amanuensis.domain.tuning import DROP_D, STANDARD
from amanuensis.tablature.fingering import finger
from amanuensis.tablature.text import to_text

TUNINGS = {"standard": STANDARD, "drop-d": DROP_D}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("midi", type=Path)
    parser.add_argument("--tuning", choices=TUNINGS, default="standard")
    parser.add_argument("--start", type=float, default=0.0)
    parser.add_argument("--end", type=float, default=float("inf"))
    args = parser.parse_args()

    tuning = TUNINGS[args.tuning]
    notes = [
        Note(note.start, note.end, Pitch(note.pitch), note.velocity / 127)
        for instrument in pretty_midi.PrettyMIDI(str(args.midi)).instruments
        for note in instrument.notes
        if args.start <= note.start < args.end
    ]
    print(to_text(finger(notes, tuning), tuning))


if __name__ == "__main__":
    main()
