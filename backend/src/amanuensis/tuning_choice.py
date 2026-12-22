from enum import StrEnum

from amanuensis.domain.instrument import Instrument
from amanuensis.domain.note import Note
from amanuensis.domain.tuning import DROP_D, DROP_D_BASS, STANDARD, STANDARD_BASS, Tuning

STRAY_SHARE = 0.01


class TuningName(StrEnum):
    STANDARD = "standard"
    DROP_D = "drop-d"


TUNINGS: dict[Instrument, dict[TuningName, Tuning]] = {
    Instrument.GUITAR: {TuningName.STANDARD: STANDARD, TuningName.DROP_D: DROP_D},
    Instrument.BASS: {TuningName.STANDARD: STANDARD_BASS, TuningName.DROP_D: DROP_D_BASS},
}


def likely_tuning(notes: list[Note], instrument: Instrument) -> TuningName:
    standard, drop_d = (TUNINGS[instrument][name] for name in TuningName)
    low = sum(
        bool(drop_d.positions(note.pitch)) and not standard.positions(note.pitch) for note in notes
    )
    return TuningName.DROP_D if low > STRAY_SHARE * len(notes) else TuningName.STANDARD
