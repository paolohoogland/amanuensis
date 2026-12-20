import numpy as np

from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch
from amanuensis.note_filters import audible_notes, merge_unisons

RATE = 1000
A3, E4 = Pitch.from_name("A3"), Pitch.from_name("E4")


def test_merges_the_same_pitch_starting_together_into_the_longest_note() -> None:
    notes = [Note(1.0, 1.5, A3, 0.8), Note(1.0, 2.0, A3, 0.8), Note(1.0, 1.2, E4, 0.8)]

    assert merge_unisons(notes) == [Note(1.0, 1.2, E4, 0.8), Note(1.0, 2.0, A3, 0.8)]


def test_keeps_a_repeated_note() -> None:
    notes = [Note(1.0, 2.0, A3, 0.8), Note(1.5, 2.0, A3, 0.8)]

    assert merge_unisons(notes) == notes


def test_drops_notes_that_start_in_silence_or_after_the_end() -> None:
    signal = np.concatenate([np.zeros(RATE), 0.3 * np.ones(RATE), np.zeros(RATE)])
    played, silent, late = Note(1.2, 1.5, A3, 0.8), Note(2.5, 2.8, A3, 0.8), Note(3.5, 4, E4, 0.8)

    assert audible_notes([played, silent, late], signal, RATE) == [played]


def test_keeps_a_quiet_note() -> None:
    note = Note(0.1, 0.5, A3, 0.8)

    assert audible_notes([note], 0.001 * np.ones(RATE), RATE) == [note]
