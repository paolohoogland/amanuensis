from collections import defaultdict
from dataclasses import replace
from itertools import pairwise

from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch

MAX_GAP = 0.02


def merge_retriggers(notes: list[Note], max_gap: float = MAX_GAP) -> list[Note]:
    by_pitch: dict[Pitch, list[Note]] = defaultdict(list)
    for note in sorted(notes):
        by_pitch[note.pitch].append(note)
    return sorted(note for group in by_pitch.values() for note in _merge(group, max_gap))


def _merge(notes: list[Note], max_gap: float) -> list[Note]:
    merged = [notes[0]]
    for previous, note in pairwise(notes):
        held = merged[-1]
        if note.start - held.end <= max_gap and note.amplitude <= previous.amplitude:
            merged[-1] = replace(held, end=max(held.end, note.end))
        else:
            merged.append(note)
    return merged
