from dataclasses import dataclass
from itertools import combinations, product

from amanuensis.domain.note import Note
from amanuensis.domain.tuning import Position, Tuning

STRUM = 0.03
REACH = 4
CANDIDATES = 40
MOVE_COST = 2.0
HEIGHT_COST = 0.1
STRETCH_COST = 1.0
OVERREACH_COST = 10.0
STRING_COST = 0.5

Shape = tuple[Position, ...]


@dataclass(frozen=True)
class TabNote:
    note: Note
    position: Position


@dataclass(frozen=True)
class Tab:
    chords: list[list[TabNote]]
    unplayable: list[Note]

    @property
    def notes(self) -> list[TabNote]:
        return [note for chord in self.chords for note in chord]


@dataclass(frozen=True)
class _Path:
    cost: float
    hand: float
    shape: Shape
    previous: "_Path | None"


def finger(notes: list[Note], tuning: Tuning) -> Tab:
    return finger_strums(strums(notes), tuning)


def finger_strums(groups: list[list[Note]], tuning: Tuning) -> Tab:
    unplayable: list[Note] = []
    chords: list[list[Note]] = []
    paths: list[_Path] = []
    for group in groups:
        playable = [note for note in group if tuning.positions(note.pitch)]
        if not playable:
            unplayable += group
            continue
        chord, shapes = _shapes(playable, tuning)
        unplayable += [note for note in group if note not in chord]
        chords.append(chord)
        paths = [_best_path(paths, shape) for shape in shapes]
    return Tab(_trace(paths, chords), sorted(unplayable))


def strums(notes: list[Note]) -> list[list[Note]]:
    groups: list[list[Note]] = []
    for note in sorted(notes):
        if groups and note.start - groups[-1][0].start <= STRUM:
            groups[-1].append(note)
        else:
            groups.append([note])
    return groups


def _shapes(group: list[Note], tuning: Tuning) -> tuple[list[Note], list[Shape]]:
    for size in range(min(len(group), len(tuning.strings)), 0, -1):
        options = [
            (list(chord), shape)
            for chord in combinations(group, size)
            for shape in product(*(tuning.positions(note.pitch) for note in chord))
            if len({position.string for position in shape}) == size
        ]
        if options:
            chord = min(options, key=lambda option: _shape_cost(option[1]))[0]
            shapes = [shape for other, shape in options if other == chord]
            return chord, sorted(shapes, key=_shape_cost)[:CANDIDATES]
    raise ValueError("A strum needs at least one playable note")


def _shape_cost(shape: Shape) -> float:
    frets = [position.fret for position in shape if position.fret > 0]
    if not frets:
        return 0.0
    stretch = max(frets) - min(frets)
    return (
        HEIGHT_COST * min(frets) + STRETCH_COST * stretch + OVERREACH_COST * max(0, stretch - REACH)
    )


def _best_path(paths: list[_Path], shape: Shape) -> _Path:
    frets = [position.fret for position in shape if position.fret > 0]
    cost = _shape_cost(shape)
    if not paths:
        return _Path(cost, min(frets, default=0), shape, None)
    return min(
        (_extend(path, shape, frets, cost) for path in paths), key=lambda extended: extended.cost
    )


def _extend(path: _Path, shape: Shape, frets: list[int], cost: float) -> _Path:
    hand = _move(path.hand, frets)
    crossing = abs(_middle_string(path.shape) - _middle_string(shape))
    total = path.cost + cost + MOVE_COST * abs(hand - path.hand) + STRING_COST * crossing
    return _Path(total, hand, shape, path)


def _move(hand: float, frets: list[int]) -> float:
    if not frets:
        return hand
    if min(frets) < hand:
        return min(frets)
    return max(hand, max(frets) - REACH + 1)


def _middle_string(shape: Shape) -> float:
    return sum(position.string for position in shape) / len(shape)


def _trace(paths: list[_Path], chords: list[list[Note]]) -> list[list[TabNote]]:
    path = min(paths, key=lambda candidate: candidate.cost, default=None)
    played: list[list[TabNote]] = []
    for chord in reversed(chords):
        assert path is not None
        played.append(
            [TabNote(note, position) for note, position in zip(chord, path.shape, strict=True)]
        )
        path = path.previous
    return played[::-1]
