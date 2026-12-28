from dataclasses import dataclass
from itertools import combinations, pairwise, product

from amanuensis.domain.note import Note
from amanuensis.domain.tuning import Position, Tuning
from amanuensis.grips import Grips, Shape, grips, move_costs, shape_cost
from amanuensis.hand_path import cheapest_path, regrets
from amanuensis.repeats import agree, likeness

STRUM = 0.03
CANDIDATES = 40
ROUNDS = 6
AGREEMENT = 8.0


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


def finger(notes: list[Note], tuning: Tuning) -> Tab:
    return finger_strums(strums(notes), tuning)


def finger_strums(groups: list[list[Note]], tuning: Tuning) -> Tab:
    unplayable: list[Note] = []
    chords: list[Grips] = []
    for group in groups:
        playable = [note for note in group if tuning.positions(note.pitch)]
        chord, shapes = _shapes(playable, tuning) if playable else ([], [])
        unplayable += [note for note in group if note not in chord]
        if chord:
            chords.append(grips(chord, shapes))
    return Tab(_play(chords), sorted(unplayable))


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
            chord = min(options, key=lambda option: shape_cost(option[1]))[0]
            shapes = [shape for other, shape in options if other == chord]
            return chord, sorted(shapes, key=shape_cost)[:CANDIDATES]
    raise ValueError("A strum needs at least one playable note")


def _play(chords: list[Grips]) -> list[list[TabNote]]:
    if not chords:
        return []
    moves = [move_costs(first, second) for first, second in pairwise(chords)]
    alike = likeness([{note.pitch.midi for note in chord.notes} for chord in chords])
    costs = [chord.costs for chord in chords]
    for _ in range(ROUNDS):
        wishes = agree(chords, regrets(costs, moves), alike)
        costs = [chord.costs + AGREEMENT * wish for chord, wish in zip(chords, wishes, strict=True)]
    return [
        [
            TabNote(note, position)
            for note, position in zip(chord.notes, chord.shapes[grip], strict=True)
        ]
        for chord, grip in zip(chords, cheapest_path(costs, moves), strict=True)
    ]
