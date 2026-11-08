import numpy as np

from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch
from amanuensis.guitar_assignment import assign_by_pan

RATE = 44100
A3, C4, E4 = Pitch.from_name("A3"), Pitch.from_name("C4"), Pitch.from_name("E4")


def tone(pitch: Pitch, start: float, end: float, seconds: float = 2.0) -> np.ndarray:
    time = np.arange(int(RATE * seconds)) / RATE
    wave = 0.3 * np.sin(2 * np.pi * pitch.frequency * time)
    return np.where((time >= start) & (time < end), wave, 0.0).astype(np.float32)


def panned(signal: np.ndarray, left: float, right: float) -> np.ndarray:
    return np.stack([signal * left, signal * right], axis=1)


def note(pitch: Pitch, start: float, end: float) -> Note:
    return Note(start, end, pitch, 0.5)


def test_gives_each_note_to_the_guitar_on_its_side() -> None:
    audio = panned(tone(A3, 0, 2), 1.0, 0.2) + panned(tone(E4, 0, 2), 0.2, 1.0)

    first, second = assign_by_pan([note(A3, 0, 2), note(E4, 0, 2)], audio, RATE)

    assert first == [note(A3, 0, 2)]
    assert second == [note(E4, 0, 2)]


def test_follows_each_guitar_over_time() -> None:
    audio = (
        panned(tone(A3, 0, 1), 1.0, 0.2)
        + panned(tone(C4, 1, 2), 1.0, 0.2)
        + panned(tone(E4, 0, 2), 0.2, 1.0)
    )
    notes = [note(A3, 0, 1), note(E4, 0, 2), note(C4, 1, 2)]

    first, second = assign_by_pan(notes, audio, RATE)

    assert first == [note(A3, 0, 1), note(C4, 1, 2)]
    assert second == [note(E4, 0, 2)]


def test_gives_every_note_to_guitar_one_when_all_share_a_position() -> None:
    audio = panned(tone(A3, 0, 2) + tone(E4, 0, 2), 1.0, 1.0)
    notes = [note(A3, 0, 2), note(E4, 0, 2)]

    assert assign_by_pan(notes, audio, RATE) == (notes, [])


def test_nothing_to_assign_without_notes() -> None:
    assert assign_by_pan([], panned(tone(A3, 0, 2), 1.0, 1.0), RATE) == ([], [])
