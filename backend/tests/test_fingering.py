from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch
from amanuensis.domain.tuning import DROP_D, STANDARD, Position
from amanuensis.fingering import Tab, finger, finger_strums


def phrase(*names: str, step: float = 0.25) -> list[Note]:
    return [
        Note(index * step, index * step + 0.2, Pitch.from_name(name), 0.8)
        for index, name in enumerate(names)
    ]


def chord(*names: str, start: float = 0.0) -> list[Note]:
    return [Note(start, start + 1.0, Pitch.from_name(name), 0.8) for name in names]


PICKUP = ["C#4", "B3", "G#4"]
RUN = ["D#3", "E3", "F#3", "G#3", "B3", "E4", "F#4", "G#4"]
HIGH = ["F#4", "B4", "B4", "G#5", "B4"]


def places(tab: Tab, start: int, length: int) -> list[Position]:
    return [note.position for note in tab.notes[start : start + length]]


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


def test_plays_a_phrase_in_the_same_place_every_time() -> None:
    loop = [*PICKUP, *RUN, *PICKUP, *HIGH]

    tab = finger(phrase(*loop * 6, step=0.2), STANDARD)

    rounds = [places(tab, index * len(loop), len(loop)) for index in range(6)]
    assert all(played == rounds[0] for played in rounds)


def test_a_high_note_does_not_move_the_phrase_after_it() -> None:
    names = [*PICKUP, *RUN, *HIGH, *PICKUP, *RUN]

    tab = finger(phrase(*names, step=0.2), STANDARD)

    length = len(PICKUP) + len(RUN)
    assert places(tab, len(names) - length, length) == places(tab, 0, length)


def test_knows_a_phrase_again_when_a_note_is_missing() -> None:
    whole = [*PICKUP, *RUN, *HIGH]
    torn = [*PICKUP, *RUN[1:], *HIGH]

    tab = finger(phrase(*whole, *torn, *whole, step=0.2), STANDARD)

    first = places(tab, 0, len(whole))
    assert places(tab, len(whole), len(torn)) == [*first[:3], *first[4:]]
    assert places(tab, len(whole) + len(torn), len(whole)) == first


def test_keeps_the_shape_of_a_chord_that_lost_a_note() -> None:
    full = ["A2", "E3", "A3", "C#4", "E4"]
    strummed = [
        chord(*(full if index != 2 else full[:3] + full[4:]), start=index * 1.5)
        for index in range(5)
    ]

    tab = finger_strums(strummed, STANDARD)

    shapes = [{note.note.pitch: note.position for note in played} for played in tab.chords]
    assert all(shapes[0][pitch] == position for pitch, position in shapes[2].items())


def test_may_play_the_same_notes_elsewhere_in_another_passage() -> None:
    low = ["E3", "G3", "A3", "B3", "D4", "E4"]
    high = ["E4", "G5", "A5", "B5", "D6", "E6"]

    tab = finger(phrase(*low * 4, *high * 4, step=0.15), STANDARD)

    low_e = {note.position for note in tab.notes[: len(low) * 4] if note.note.pitch.name == "E4"}
    high_e = {note.position for note in tab.notes[-len(high) * 3 :] if note.note.pitch.name == "E4"}
    assert max(position.fret for position in low_e) < min(position.fret for position in high_e)
