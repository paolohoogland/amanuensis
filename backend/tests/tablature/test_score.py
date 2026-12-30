import random

import pytest

from amanuensis.bars.grid import BarGrid
from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch
from amanuensis.domain.tuning import STANDARD
from amanuensis.tablature.score import Bar, Event, Score, write_score

SLOT = 0.125


def grid(bars: int = 1, beats_per_bar: int = 4, start: float = 0.0) -> BarGrid:
    return mixed_grid([beats_per_bar] * bars, start)


def mixed_grid(lengths: list[int], start: float = 0.0) -> BarGrid:
    return BarGrid(tuple(start + beat * 0.5 for beat in range(sum(lengths) + 1)), tuple(lengths))


def note(name: str, first: float, last: float) -> Note:
    return Note(first * SLOT, last * SLOT, Pitch.from_name(name), 0.8)


def lengths(bar: Bar) -> list[int]:
    return [event.slots for event in bar.events]


def names(event: Event) -> list[str]:
    return [played.note.pitch.name for played in event.notes]


def test_quarter_notes_fill_a_bar() -> None:
    notes = [note("E4", slot, slot + 4) for slot in (0, 4, 8, 12)]

    (bar,) = write_score(notes, grid(), STANDARD).bars

    assert lengths(bar) == [4, 4, 4, 4]
    assert [names(event) for event in bar.events] == [["E4"]] * 4


def test_notes_snap_to_the_nearest_sixteenth() -> None:
    notes = [note("E4", 0.3, 1.8), note("G4", 1.7, 4.2), note("A4", 4.4, 16)]

    (bar,) = write_score(notes, grid(), STANDARD).bars

    assert lengths(bar) == [2, 2, 12]


def test_a_short_gap_is_not_written() -> None:
    notes = [note("E4", 0, 3), note("G4", 4, 16)]

    (bar,) = write_score(notes, grid(), STANDARD).bars

    assert lengths(bar) == [4, 12]


def test_silence_becomes_a_rest() -> None:
    notes = [note("E4", 4, 8), note("G4", 12, 16)]

    (bar,) = write_score(notes, grid(), STANDARD).bars

    assert lengths(bar) == [4, 4, 4, 4]
    assert [names(event) for event in bar.events] == [[], ["E4"], [], ["G4"]]


def test_a_note_stops_when_the_next_one_starts() -> None:
    notes = [note("E2", 0, 16), note("E4", 8, 16)]

    (bar,) = write_score(notes, grid(), STANDARD).bars

    assert lengths(bar) == [8, 8]


def test_a_note_held_over_a_bar_line_is_tied() -> None:
    first, second = write_score([note("E4", 12, 20)], grid(bars=2), STANDARD).bars

    assert (first.events[-1].slots, first.events[-1].tied) == (4, False)
    assert (second.events[0].slots, second.events[0].tied) == (4, True)
    assert names(second.events[0]) == ["E4"]
    assert not any(event.tied for event in second.events[1:])


def test_a_length_that_hides_the_beat_is_split_and_tied() -> None:
    (bar,) = write_score([note("E4", 3, 8), note("G4", 8, 16)], grid(), STANDARD).bars

    assert [(event.slots, event.tied) for event in bar.events[1:]] == [
        (1, False),
        (4, True),
        (8, False),
    ]


def test_notes_in_the_same_sixteenth_make_a_chord() -> None:
    (bar,) = write_score([note("E2", 0, 16), note("B2", 0.4, 16)], grid(), STANDARD).bars

    assert lengths(bar) == [16]
    assert names(bar.events[0]) == ["E2", "B2"]
    assert len({played.position.string for played in bar.events[0].notes}) == 2


def test_a_pitch_is_written_once_per_sixteenth() -> None:
    (bar,) = write_score([note("E4", 0, 0.3), note("E4", 0.4, 16)], grid(), STANDARD).bars

    assert lengths(bar) == [16]
    assert names(bar.events[0]) == ["E4"]


def test_bars_follow_the_grid() -> None:
    score = write_score([note("E4", 0, 4)], grid(bars=3, beats_per_bar=3, start=-0.5), STANDARD)

    assert score.tuning == STANDARD
    assert [(bar.start, bar.beats, bar.tempo) for bar in score.bars] == [
        (-0.5, 3, pytest.approx(120)),
        (1.0, 3, pytest.approx(120)),
        (2.5, 3, pytest.approx(120)),
    ]
    assert names(score.bars[0].events[1]) == ["E4"]


def test_bars_can_have_different_lengths() -> None:
    notes = [note("E4", slot, slot + 4) for slot in range(0, 56, 4)]

    score = write_score(notes, mixed_grid([4, 2, 3, 5]), STANDARD)

    assert [bar.beats for bar in score.bars] == [4, 2, 3, 5]
    assert [lengths(bar) for bar in score.bars] == [[4] * 4, [4] * 2, [4] * 3, [4] * 5]


def test_a_song_without_notes_is_all_rests() -> None:
    score = write_score([], grid(bars=2), STANDARD)

    assert score.bars == [Bar(0.0, 4, 120.0, (Event(16),)), Bar(2.0, 4, 120.0, (Event(16),))]


def test_reports_the_notes_it_cannot_play() -> None:
    low = note("C2", 0, 4)

    score = write_score([low, note("E4", 0, 4)], grid(), STANDARD)

    assert score.unplayable == [low]


def test_bars_are_full_and_no_note_is_lost() -> None:
    chance = random.Random(1)
    notes = [
        Note(start, start + chance.uniform(0.02, 2), Pitch(chance.randint(38, 90)), 0.8)
        for start in sorted(chance.uniform(0, 31.9) for _ in range(200))
    ]

    score = write_score(notes, mixed_grid([4, 7, 3, 2, 5, 6, 4, 4, 7, 5, 6, 3, 4, 4]), STANDARD)

    assert all(sum(lengths(bar)) == 4 * bar.beats for bar in score.bars)
    assert written(score) | pitches(score.unplayable) == pitches(notes)


def written(score: Score) -> set[tuple[int, int]]:
    return pitches(
        [played.note for bar in score.bars for event in bar.events for played in event.notes]
    )


def pitches(notes: list[Note]) -> set[tuple[int, int]]:
    return {(round(note.start / SLOT), note.pitch.midi) for note in notes}
