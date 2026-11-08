from io import BytesIO

import pretty_midi
import pytest

from amanuensis.domain.instrument import Instrument
from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch
from amanuensis.midi_export import to_midi


def read(data: bytes) -> pretty_midi.Instrument:
    return pretty_midi.PrettyMIDI(BytesIO(data)).instruments[0]


def test_writes_every_note_with_its_timing_and_pitch() -> None:
    notes = [Note(0.0, 0.5, Pitch(40), 0.5), Note(0.5, 1.25, Pitch(45), 1.0)]

    written = read(to_midi(notes, Instrument.GUITAR)).notes

    assert [(note.pitch, note.start, note.end) for note in written] == [
        (40, pytest.approx(0.0, abs=1e-2), pytest.approx(0.5, abs=1e-2)),
        (45, pytest.approx(0.5, abs=1e-2), pytest.approx(1.25, abs=1e-2)),
    ]


def test_turns_amplitude_into_velocity() -> None:
    notes = [Note(0.0, 0.5, Pitch(40), 1.0), Note(0.5, 1.0, Pitch(40), 0.0)]

    assert [note.velocity for note in read(to_midi(notes, Instrument.GUITAR)).notes] == [127, 1]


@pytest.mark.parametrize(
    ("instrument", "program", "name"),
    [(Instrument.GUITAR, 25, "guitar"), (Instrument.BASS, 33, "bass")],
)
def test_uses_a_sound_matching_the_instrument(
    instrument: Instrument, program: int, name: str
) -> None:
    track = read(to_midi([Note(0.0, 0.5, Pitch(40), 0.5)], instrument))

    assert track.program == program
    assert track.name == name
