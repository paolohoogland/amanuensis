from dataclasses import dataclass

import numpy as np

from amanuensis.domain.note import Note
from amanuensis.domain.tuning import LAST_FRET, Position

SPAN = 3
REACH = 4
HEIGHT_COST = 0.04
STRETCH_COST = 1.0
OVERREACH_COST = 5.0
OPEN_STRING_COST = 1.0
OPEN_POSITION = 4
MOVE_COST = 2.0
QUICK_MOVE = 0.8
SHORTEST_GAP = 0.02
STRING_COST = 0.2

Shape = tuple[Position, ...]


@dataclass(frozen=True, eq=False)
class Grips:
    notes: list[Note]
    shapes: list[Shape]
    hands: np.ndarray
    strings: np.ndarray
    costs: np.ndarray


def grips(notes: list[Note], shapes: list[Shape]) -> Grips:
    held = [(shape, hand) for shape in shapes for hand in _hands(shape)]
    return Grips(
        notes,
        [shape for shape, _ in held],
        np.array([hand for _, hand in held], dtype=float),
        np.array([sum(position.string for position in shape) / len(shape) for shape, _ in held]),
        np.array([_grip_cost(shape, hand) for shape, hand in held]),
    )


def move_costs(first: Grips, second: Grips) -> np.ndarray:
    gap = max(second.notes[0].start - first.notes[0].start, SHORTEST_GAP)
    hurry = min(1.0, QUICK_MOVE / gap)
    distances = np.abs(np.subtract.outer(first.hands, second.hands))
    crossings = np.abs(np.subtract.outer(first.strings, second.strings))
    costs: np.ndarray = MOVE_COST * hurry * distances + STRING_COST * crossings
    return costs


def shape_cost(shape: Shape) -> float:
    return HEIGHT_COST * min(_fretted(shape), default=0) + _stretch_cost(shape)


def _grip_cost(shape: Shape, hand: int) -> float:
    open_strings = len(shape) - len(_fretted(shape))
    out_of_place = OPEN_STRING_COST * open_strings * max(0, hand - OPEN_POSITION)
    return HEIGHT_COST * hand + out_of_place + _stretch_cost(shape)


def _stretch_cost(shape: Shape) -> float:
    frets = _fretted(shape)
    stretch = max(frets, default=0) - min(frets, default=0)
    return STRETCH_COST * stretch + OVERREACH_COST * max(0, stretch - REACH)


def _hands(shape: Shape) -> range:
    frets = _fretted(shape)
    if not frets:
        return range(1, LAST_FRET - SPAN + 1)
    return range(max(1, min(max(frets) - SPAN, min(frets))), min(frets) + 1)


def _fretted(shape: Shape) -> list[int]:
    return [position.fret for position in shape if position.fret > 0]
