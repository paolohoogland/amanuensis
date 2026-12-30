from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch
from amanuensis.domain.tuning import DROP_D, STANDARD, Position
from amanuensis.tablature.fingering import Tab, finger, finger_strums


def phrase(*names: str, step: float = 0.25) -> list[Note]:
    return [
        Note(index * step, index * step + 0.2, Pitch.from_name(name), 0.8)
        for index, name in enumerate(names)
    ]


def chord(*names: str, start: float = 0.0) -> list[Note]:
    return [Note(start, start + 1.0, Pitch.from_name(name), 0.8) for name in names]


def positions(tab: Tab) -> list[tuple[int, int]]:
    return [(note.position.string, note.position.fret) for note in tab.notes]


def test_every_position_plays_its_own_note() -> None:
    notes = phrase("A3", "C4", "D4", "E4", "G4", "A4", "C5", "D5", "E5")

    tab = finger(notes, STANDARD)

    assert [played.note for played in tab.notes] == notes
    assert all(STANDARD.pitch_at(played.position) == played.note.pitch for played in tab.notes)


def test_keeps_the_hand_in_one_place_during_a_lick() -> None:
    tab = finger(phrase("A4", "C5", "D5", "C5", "A4", "G4", "E4", "D4", "C4", "A3"), STANDARD)

    frets = [fret for _, fret in positions(tab) if fret > 0]
    assert max(frets) - min(frets) <= 4


def test_plays_an_open_chord_in_its_usual_shape() -> None:
    tab = finger(chord("C3", "E3", "G3", "C4", "E4"), STANDARD)

    assert sorted(positions(tab)) == [(1, 0), (2, 1), (3, 0), (4, 2), (5, 3)]


def test_never_puts_two_notes_of_a_chord_on_one_string() -> None:
    tab = finger(chord("E2", "B2", "E3", "G#3", "B3", "E4"), STANDARD)

    strings = [string for string, _ in positions(tab)]
    assert len(strings) == len(set(strings)) == 6


def test_groups_the_slightly_spread_notes_of_a_strum() -> None:
    strum = [
        Note(0.00, 1.0, Pitch.from_name("E2"), 0.8),
        Note(0.02, 1.0, Pitch.from_name("F2"), 0.8),
    ]

    tab = finger(strum, STANDARD)

    assert len(tab.notes) + len(tab.unplayable) == 2
    assert len({note.position.string for note in tab.notes}) == len(tab.notes)


def test_uses_the_chosen_tuning() -> None:
    tab = finger(phrase("D2"), DROP_D)

    assert [played.position for played in tab.notes] == [Position(string=6, fret=0)]


def test_reports_the_notes_it_cannot_place() -> None:
    notes = phrase("D2", "A2")

    tab = finger(notes, STANDARD)

    assert [played.note for played in tab.notes] == notes[1:]
    assert tab.unplayable == notes[:1]


def test_keeps_what_it_can_of_an_impossible_chord() -> None:
    notes = chord("E2", "F2", "A2")

    tab = finger(notes, STANDARD)

    assert len(tab.notes) == 2
    assert len(tab.unplayable) == 1


def test_fingers_nothing_when_there_is_nothing_to_play() -> None:
    assert finger([], STANDARD) == Tab([], [])


def test_fingers_strums_that_are_already_grouped() -> None:
    late = Note(0.1, 1.0, Pitch.from_name("B2"), 0.8)

    tab = finger_strums([[*chord("E2"), late], chord("E4", start=0.5)], STANDARD)

    assert [len(played) for played in tab.chords] == [2, 1]


def test_a_strum_with_more_notes_than_strings_keeps_what_fits() -> None:
    crowd = chord("E2", "A2", "D3", "G3", "B3", "E4", "G4", "A4")

    tab = finger(crowd, STANDARD)

    assert (len(tab.notes), len(tab.unplayable)) == (6, 2)
