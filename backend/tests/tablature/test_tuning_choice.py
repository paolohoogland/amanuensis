import pytest

from amanuensis.domain.instrument import Instrument
from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch
from amanuensis.tablature.tuning_choice import TUNINGS, TuningName, likely_tuning


def notes(*names: str) -> list[Note]:
    return [Note(i, i + 1, Pitch.from_name(name), 0.8) for i, name in enumerate(names)]


@pytest.mark.parametrize(
    ("instrument", "names", "tuning"),
    [
        (Instrument.GUITAR, ("E2", "A2"), TuningName.STANDARD),
        (Instrument.GUITAR, ("D2", "A2"), TuningName.DROP_D),
        (Instrument.BASS, ("E1", "A1"), TuningName.STANDARD),
        (Instrument.BASS, ("D1", "A1"), TuningName.DROP_D),
        (Instrument.GUITAR, (), TuningName.STANDARD),
    ],
)
def test_low_notes_call_for_drop_d(
    instrument: Instrument, names: tuple[str, ...], tuning: TuningName
) -> None:
    assert likely_tuning(notes(*names), instrument) == tuning


def test_a_stray_low_note_does_not_retune_the_song() -> None:
    assert likely_tuning(notes("D2", *["E2"] * 200), Instrument.GUITAR) == TuningName.STANDARD


def test_notes_too_low_for_both_tunings_do_not_count() -> None:
    assert likely_tuning(notes("C2", "E2"), Instrument.GUITAR) == TuningName.STANDARD


def test_bass_has_four_strings_and_guitar_six() -> None:
    counts = {
        instrument: {len(tuning.strings) for tuning in tunings.values()}
        for instrument, tunings in TUNINGS.items()
    }

    assert counts == {Instrument.GUITAR: {6}, Instrument.BASS: {4}}
