from collections.abc import Iterator
from pathlib import Path

import pytest
from muscriptor import NoteEndEvent, NoteStartEvent
from muscriptor.events import ProgressEvent

from amanuensis.adapters import muscriptor_transcriber as transcriber_module
from amanuensis.adapters.demucs_separator import detect_devices
from amanuensis.adapters.muscriptor_transcriber import AMPLITUDE, GUITARS, MuscriptorTranscriber
from amanuensis.device import Device, resolve_device
from amanuensis.domain.instrument import Instrument
from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch
from tests.wav import write_pluck

Event = NoteStartEvent | NoteEndEvent | ProgressEvent


def played(index: int, instrument: str, pitch: int, start: float, end: float) -> list[Event]:
    opening = NoteStartEvent(pitch=pitch, start_time=start, index=index, instrument=instrument)
    return [opening, NoteEndEvent(end_time=end, start_event=opening)]


class FakeModel:
    def __init__(self, events: list[Event]) -> None:
        self.events = events
        self.calls: list[tuple[Path, list[str] | None]] = []

    def transcribe(self, audio: Path, instruments: list[str] | None) -> Iterator[Event]:
        self.calls.append((audio, instruments))
        yield from self.events


def transcriber_hearing(
    monkeypatch: pytest.MonkeyPatch, *notes: list[Event]
) -> tuple[MuscriptorTranscriber, FakeModel]:
    model = FakeModel([ProgressEvent(0, 1), *(event for note in notes for event in note)])
    monkeypatch.setattr(
        transcriber_module.TranscriptionModel, "load_model", lambda **settings: model
    )
    return MuscriptorTranscriber(Device.CPU), model


def test_gathers_every_kind_of_guitar_in_order(monkeypatch: pytest.MonkeyPatch) -> None:
    transcriber, _ = transcriber_hearing(
        monkeypatch,
        played(0, "distorted_electric_guitar", 64, 1.0, 1.5),
        played(1, "clean_electric_guitar", 57, 0.5, 0.9),
        played(2, "acoustic_guitar", 52, 0.0, 0.4),
        played(3, "electric_bass", 28, 0.0, 1.0),
        played(4, "drums", 36, 0.0, 0.01),
    )

    assert transcriber.transcribe(Path("song.mp3"), Instrument.GUITAR, isolated=False) == [
        Note(0.0, 0.4, Pitch(52), AMPLITUDE),
        Note(0.5, 0.9, Pitch(57), AMPLITUDE),
        Note(1.0, 1.5, Pitch(64), AMPLITUDE),
    ]


def test_listens_to_a_song_once_for_all_its_instruments(monkeypatch: pytest.MonkeyPatch) -> None:
    transcriber, model = transcriber_hearing(
        monkeypatch,
        played(0, "distorted_electric_guitar", 64, 0.0, 1.0),
        played(1, "electric_bass", 28, 0.0, 1.0),
    )

    transcriber.transcribe(Path("song.mp3"), Instrument.GUITAR, isolated=False)
    bass = transcriber.transcribe(Path("song.mp3"), Instrument.BASS, isolated=False)

    assert bass == [Note(0.0, 1.0, Pitch(28), AMPLITUDE)]
    assert model.calls == [(Path("song.mp3"), None)]


def test_listens_to_each_song(monkeypatch: pytest.MonkeyPatch) -> None:
    transcriber, model = transcriber_hearing(monkeypatch)

    transcriber.transcribe(Path("one.mp3"), Instrument.GUITAR, isolated=False)
    transcriber.transcribe(Path("two.mp3"), Instrument.GUITAR, isolated=False)

    assert model.calls == [(Path("one.mp3"), None), (Path("two.mp3"), None)]


def test_expects_only_guitars_in_an_isolated_stem(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    transcriber, model = transcriber_hearing(monkeypatch)
    write_pluck(tmp_path / "guitar_2.wav")

    transcriber.transcribe(tmp_path / "guitar_2.wav", Instrument.GUITAR, isolated=True)

    assert model.calls == [(tmp_path / "guitar_2.wav", GUITARS)]
    assert GUITARS == ["acoustic_guitar", "clean_electric_guitar", "distorted_electric_guitar"]


def test_ignores_notes_made_up_in_the_silence_of_an_isolated_stem(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    transcriber, _ = transcriber_hearing(
        monkeypatch,
        played(0, "clean_electric_guitar", 57, 0.1, 0.3),
        played(1, "clean_electric_guitar", 57, 1.0, 1.5),
        played(2, "clean_electric_guitar", 57, 3.0, 3.5),
    )
    write_pluck(tmp_path / "guitar_2.wav", seconds=2.0, lead_in=0.5)

    notes = transcriber.transcribe(tmp_path / "guitar_2.wav", Instrument.GUITAR, isolated=True)

    assert notes == [Note(1.0, 1.5, Pitch(57), AMPLITUDE)]


def test_writes_a_note_heard_as_two_kinds_of_guitar_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    transcriber, _ = transcriber_hearing(
        monkeypatch,
        played(0, "clean_electric_guitar", 57, 1.0, 1.5),
        played(1, "acoustic_guitar", 57, 1.0, 2.0),
    )

    notes = transcriber.transcribe(Path("song.mp3"), Instrument.GUITAR, isolated=False)

    assert notes == [Note(1.0, 2.0, Pitch(57), AMPLITUDE)]


def test_keeps_a_note_that_ends_as_it_starts(monkeypatch: pytest.MonkeyPatch) -> None:
    transcriber, _ = transcriber_hearing(
        monkeypatch, played(0, "distorted_electric_guitar", 64, 2.0, 2.0)
    )

    notes = transcriber.transcribe(Path("song.mp3"), Instrument.GUITAR, isolated=False)

    assert len(notes) == 1
    assert notes[0].duration == pytest.approx(0.01)


@pytest.mark.slow
def test_runs_the_real_model(tmp_path: Path) -> None:
    write_pluck(tmp_path / "pluck.wav", hertz=110.0, lead_in=0.5)
    device = resolve_device(detect_devices())

    notes = MuscriptorTranscriber(device).transcribe(
        tmp_path / "pluck.wav", Instrument.GUITAR, isolated=False
    )

    assert notes == sorted(notes)
