import numpy as np

from amanuensis.domain.note import Note

LISTEN = 0.05
SILENCE_DB = -80.0


def audible_notes(
    notes: list[Note], signal: np.ndarray, rate: int, silence_db: float = SILENCE_DB
) -> list[Note]:
    mono = signal.reshape(len(signal), -1).mean(axis=1)
    floor = 10 ** (silence_db / 10)

    def heard(note: Note) -> bool:
        onset = mono[int(note.start * rate) : int((note.start + LISTEN) * rate)]
        return onset.size > 0 and float(np.mean(onset**2)) > floor

    return [note for note in notes if heard(note)]
