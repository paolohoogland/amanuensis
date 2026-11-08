from pathlib import Path

import pytest

from amanuensis.adapters.basic_pitch_transcriber import BasicPitchTranscriber
from amanuensis.domain.instrument import Instrument
from amanuensis.domain.pitch import Pitch
from tests.wav import write_tone


@pytest.mark.slow
def test_transcribes_a_tone_into_notes(tmp_path: Path) -> None:
    write_tone(tmp_path / "tone.wav", amplitude=0.5, seconds=2.0)

    notes = BasicPitchTranscriber().transcribe(tmp_path / "tone.wav", Instrument.GUITAR)

    assert notes == sorted(notes)
    assert Pitch.from_name("A2") in {note.pitch for note in notes}
    assert max(note.duration for note in notes) > 1.0
