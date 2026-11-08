from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch
from amanuensis.domain.retriggers import merge_retriggers

E2, A2 = Pitch.from_name("E2"), Pitch.from_name("A2")


def test_merges_a_quieter_fragment_into_the_held_note() -> None:
    notes = [Note(0.0, 1.0, E2, 0.8), Note(1.0, 2.0, E2, 0.5)]

    assert merge_retriggers(notes) == [Note(0.0, 2.0, E2, 0.8)]


def test_merges_fragments_that_start_just_after_the_held_note() -> None:
    notes = [Note(0.0, 1.0, E2, 0.8), Note(1.015, 2.0, E2, 0.5)]

    assert merge_retriggers(notes) == [Note(0.0, 2.0, E2, 0.8)]


def test_keeps_a_louder_repeat_as_a_new_pick() -> None:
    notes = [Note(0.0, 1.0, E2, 0.5), Note(1.0, 2.0, E2, 0.8)]

    assert merge_retriggers(notes) == notes


def test_keeps_notes_separated_by_a_real_gap() -> None:
    notes = [Note(0.0, 1.0, E2, 0.8), Note(1.1, 2.0, E2, 0.5)]

    assert merge_retriggers(notes) == notes


def test_never_merges_different_pitches() -> None:
    notes = [Note(0.0, 1.0, E2, 0.8), Note(1.0, 2.0, A2, 0.5)]

    assert merge_retriggers(notes) == notes


def test_merges_a_chain_of_decaying_fragments() -> None:
    notes = [Note(0.0, 1.0, E2, 0.8), Note(1.0, 2.0, E2, 0.6), Note(2.0, 3.0, E2, 0.4)]

    assert merge_retriggers(notes) == [Note(0.0, 3.0, E2, 0.8)]


def test_a_fragment_louder_than_the_one_before_it_is_a_new_pick() -> None:
    notes = [Note(0.0, 1.0, E2, 0.8), Note(1.0, 2.0, E2, 0.4), Note(2.0, 3.0, E2, 0.6)]

    assert merge_retriggers(notes) == [Note(0.0, 2.0, E2, 0.8), Note(2.0, 3.0, E2, 0.6)]


def test_returns_notes_sorted_by_start_across_pitches() -> None:
    notes = [Note(1.0, 2.0, E2, 0.5), Note(0.0, 1.0, E2, 0.8), Note(0.5, 1.5, A2, 0.7)]

    assert merge_retriggers(notes) == [Note(0.0, 2.0, E2, 0.8), Note(0.5, 1.5, A2, 0.7)]


def test_nothing_to_merge_in_silence() -> None:
    assert merge_retriggers([]) == []
