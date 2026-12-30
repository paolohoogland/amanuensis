import numpy as np

from amanuensis.audio.note_filters import audible_notes
from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch

RATE = 1000
A3, E4 = Pitch.from_name("A3"), Pitch.from_name("E4")


def test_drops_notes_that_start_in_silence_or_after_the_end() -> None:
    signal = np.concatenate([np.zeros(RATE), 0.3 * np.ones(RATE), np.zeros(RATE)])
    played, silent, late = Note(1.2, 1.5, A3, 0.8), Note(2.5, 2.8, A3, 0.8), Note(3.5, 4, E4, 0.8)

    assert audible_notes([played, silent, late], signal, RATE) == [played]


def test_keeps_a_quiet_note() -> None:
    note = Note(0.1, 0.5, A3, 0.8)

    assert audible_notes([note], 0.001 * np.ones(RATE), RATE) == [note]
