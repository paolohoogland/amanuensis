from bisect import bisect_right
from collections.abc import Iterator
from dataclasses import dataclass, replace
from itertools import accumulate, pairwise

from amanuensis.bars.grid import BarGrid
from amanuensis.domain.note import Note
from amanuensis.domain.tuning import Tuning
from amanuensis.tablature.fingering import TabNote, finger_strums, strums

SLOTS_PER_BEAT = 4
SHORTEST_REST = 2
LENGTHS = (16, 12, 8, 6, 4, 3, 2, 1)


@dataclass(frozen=True)
class Event:
    slots: int
    notes: tuple[TabNote, ...] = ()
    tied: bool = False


@dataclass(frozen=True)
class Bar:
    start: float
    beats: int
    tempo: float
    events: tuple[Event, ...]


@dataclass(frozen=True)
class Score:
    tuning: Tuning
    bars: list[Bar]
    unplayable: list[Note]


@dataclass(frozen=True)
class _Span:
    first: int
    last: int
    notes: tuple[TabNote, ...] = ()


def write_score(notes: list[Note], grid: BarGrid, tuning: Tuning) -> Score:
    chords = _chords(notes, grid)
    slots = {note: slot for slot, chord in chords.items() for note in chord}
    tab = finger_strums(list(chords.values()), tuning)
    played = {slots[chord[0].note]: tuple(chord) for chord in tab.chords}
    spans = _spans(played, grid)
    lines = pairwise(accumulate(grid.bar_lengths, initial=0))
    bars = [
        Bar(start, last - first, tempo, tuple(_events(spans, first, last)))
        for start, tempo, (first, last) in zip(grid.bar_starts, grid.tempos, lines, strict=True)
    ]
    return Score(tuning, bars, tab.unplayable)


def _chords(notes: list[Note], grid: BarGrid) -> dict[int, list[Note]]:
    chords: dict[int, dict[int, Note]] = {}
    for strum in strums(notes):
        slot = min(_slot(strum[0].start, grid), _slot_count(grid) - 1)
        chord = chords.setdefault(slot, {})
        for note in strum:
            twin = chord.get(note.pitch.midi, note)
            chord[note.pitch.midi] = replace(twin, end=max(twin.end, note.end))
    return {slot: list(chord.values()) for slot, chord in chords.items()}


def _slot(time: float, grid: BarGrid) -> int:
    beat = min(max(bisect_right(grid.beats, time) - 1, 0), len(grid.beats) - 2)
    start, end = grid.beats[beat], grid.beats[beat + 1]
    return round((beat + (time - start) / (end - start)) * SLOTS_PER_BEAT)


def _slot_count(grid: BarGrid) -> int:
    return (len(grid.beats) - 1) * SLOTS_PER_BEAT


def _spans(played: dict[int, tuple[TabNote, ...]], grid: BarGrid) -> list[_Span]:
    end = _slot_count(grid)
    spans = [_Span(0, min(played, default=end))]
    for first, following in pairwise([*played, end]):
        release = _slot(max(tab_note.note.end for tab_note in played[first]), grid)
        silent = following - max(release, first + 1) >= SHORTEST_REST
        last = max(release, first + 1) if silent else following
        spans += [_Span(first, last, played[first]), _Span(last, following)]
    return spans


def _events(spans: list[_Span], first_beat: int, last_beat: int) -> Iterator[Event]:
    bar_start, bar_end = first_beat * SLOTS_PER_BEAT, last_beat * SLOTS_PER_BEAT
    for span in spans:
        position, last = max(span.first, bar_start), min(span.last, bar_end)
        while position < last:
            length = _longest(position - bar_start, last - position)
            yield Event(length, span.notes, tied=bool(span.notes) and position > span.first)
            position += length


def _longest(position: int, room: int) -> int:
    return next(length for length in LENGTHS if length <= room and _is_readable(position, length))


def _is_readable(position: int, length: int) -> bool:
    if length < SLOTS_PER_BEAT:
        return position % SLOTS_PER_BEAT + length <= SLOTS_PER_BEAT
    return position % (2 if length in (4, 6) else SLOTS_PER_BEAT) == 0
