from pathlib import Path

import pytest

from amanuensis.adapters import basic_pitch_transcriber as transcriber_module
from amanuensis.adapters.basic_pitch_transcriber import BasicPitchTranscriber
from amanuensis.domain.instrument import Instrument
from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch
from tests.wav import write_pluck


@pytest.mark.slow
def test_transcribes_a_plucked_string(tmp_path: Path) -> None:
    write_pluck(tmp_path / "pluck.wav", hertz=110.0, lead_in=0.5)

    notes = BasicPitchTranscriber().transcribe(tmp_path / "pluck.wav", Instrument.GUITAR)

    assert notes == sorted(notes)
    assert notes[0].pitch == Pitch.from_name("A2")
    assert notes[0].start == pytest.approx(0.5, abs=0.05)


def test_uses_the_settings_measured_best_on_guitarset(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: list[dict[str, object]] = []

    def fake_predict(
        audio: Path, model: object, **settings: object
    ) -> tuple[None, None, list[tuple[float, float, int, float, None]]]:
        calls.append(settings)
        return None, None, [(0.5, 1.0, 40, 0.7, None)]

    monkeypatch.setattr(transcriber_module, "predict", fake_predict)
    monkeypatch.setattr(transcriber_module, "Model", lambda path: object())

    notes = BasicPitchTranscriber().transcribe(tmp_path / "song.wav", Instrument.GUITAR)

    assert notes == [Note(0.5, 1.0, Pitch(40), 0.7)]
    assert calls == [
        {
            "onset_threshold": 0.6,
            "frame_threshold": 0.3,
            "melodia_trick": False,
            "minimum_frequency": Instrument.GUITAR.lowest.frequency,
            "maximum_frequency": Instrument.GUITAR.highest.frequency,
        }
    ]
