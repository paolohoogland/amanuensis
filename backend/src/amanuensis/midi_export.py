from io import BytesIO

import pretty_midi

from amanuensis.domain.instrument import Instrument
from amanuensis.domain.note import Note

PROGRAMS = {Instrument.GUITAR: 25, Instrument.BASS: 33}
MAX_VELOCITY = 127


def to_midi(notes: list[Note], instrument: Instrument) -> bytes:
    track = pretty_midi.Instrument(program=PROGRAMS[instrument], name=instrument.value)
    track.notes = [
        pretty_midi.Note(
            velocity=max(1, round(note.amplitude * MAX_VELOCITY)),
            pitch=note.pitch.midi,
            start=note.start,
            end=note.end,
        )
        for note in notes
    ]
    midi = pretty_midi.PrettyMIDI()
    midi.instruments.append(track)
    buffer = BytesIO()
    midi.write(buffer)
    return buffer.getvalue()
