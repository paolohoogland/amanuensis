from itertools import groupby

from amanuensis.domain.note import Note
from amanuensis.domain.tuning import DROP_D, STANDARD, Position, Tuning
from amanuensis.tablature.fingering import Tab, TabNote
from amanuensis.tablature.text import to_text


def tab(*played: tuple[float, int, int], tuning: Tuning = STANDARD) -> Tab:
    notes = [
        TabNote(
            Note(start, start + 0.1, tuning.pitch_at(Position(string, fret)), 0.8),
            Position(string, fret),
        )
        for start, string, fret in played
    ]
    return Tab([list(chord) for _, chord in groupby(notes, key=lambda n: n.note.start)], [])


def test_writes_one_column_per_moment() -> None:
    text = to_text(tab((0.0, 5, 3), (0.0, 4, 2), (0.5, 2, 1), (1.0, 1, 12)), STANDARD)

    assert text == "\n".join(
        [
            "0:00",
            "E|-----12-|",
            "B|---1----|",
            "G|--------|",
            "D|-2------|",
            "A|-3------|",
            "E|--------|",
            "",
        ]
    )


def test_names_the_strings_of_the_tuning() -> None:
    text = to_text(tab((0.0, 6, 0), tuning=DROP_D), DROP_D)

    assert text.splitlines()[-1] == "D|-0-|"


def test_starts_a_new_line_with_its_time_when_the_row_is_full() -> None:
    text = to_text(tab(*[(30.0 * index, 1, 5) for index in range(4)]), STANDARD, columns=2)

    assert [line for line in text.splitlines() if ":" in line] == ["0:00", "1:00"]
    assert text.count("E|-5-5-|") == 2


def test_lists_what_could_not_be_placed() -> None:
    note = Note(61.0, 62.0, DROP_D.pitch_at(Position(6, 0)), 0.8)

    text = to_text(Tab([], [note]), STANDARD)

    assert text == "Not playable in this tuning: D2 at 1:01\n"
