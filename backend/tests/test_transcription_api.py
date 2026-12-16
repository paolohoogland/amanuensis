from io import BytesIO
from pathlib import Path
from typing import Any

import numpy as np
import pretty_midi
import pytest
from fastapi.testclient import TestClient

from amanuensis.api import create_app
from amanuensis.audio_io import write_wav
from amanuensis.domain.instrument import Instrument
from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch
from amanuensis.guitar_split import GuitarSplitter
from amanuensis.separation import SeparationService
from amanuensis.transcription import Transcriber, TranscriptionService
from tests.fakes import FailingTranscriber, FakeTranscriber

RATE = 44100
E1, A3, E4 = Pitch.from_name("E1"), Pitch.from_name("A3"), Pitch.from_name("E4")


def tone(pitch: Pitch, left: float, right: float) -> np.ndarray:
    time = np.arange(RATE) / RATE
    wave = (0.3 * np.sin(2 * np.pi * pitch.frequency * time)).astype(np.float32)
    return np.stack([wave * left, wave * right], axis=1)


class SongSeparator:
    def separate(self, source: Path, target: Path) -> list[str]:
        write_wav(target / "drums.wav", RATE, tone(A3, 1.0, 1.0))
        write_wav(target / "bass.wav", RATE, tone(E1, 1.0, 1.0))
        write_wav(target / "guitar.wav", RATE, tone(A3, 1.0, 0.2) + tone(E4, 0.2, 1.0))
        return ["drums", "bass", "guitar"]


NOTES = {
    Instrument.BASS: [Note(0.0, 0.5, E1, 0.8), Note(0.5, 1.0, E1, 0.4)],
    Instrument.GUITAR: [Note(0.0, 1.0, A3, 0.6), Note(0.0, 1.0, E4, 0.6)],
}


def client_for(transcriber: Transcriber, tmp_path: Path) -> tuple[TestClient, str]:
    separations = SeparationService(GuitarSplitter(SongSeparator()), tmp_path)
    client = TestClient(create_app(separations, TranscriptionService(transcriber, separations)))
    response = client.post("/separations", files={"file": ("song.wav", b"song", "audio/wav")})
    return client, response.json()["id"]


@pytest.fixture
def transcriber() -> FakeTranscriber:
    return FakeTranscriber(NOTES)


@pytest.fixture
def song(transcriber: FakeTranscriber, tmp_path: Path) -> tuple[TestClient, str]:
    return client_for(transcriber, tmp_path)


def transcribe(client: TestClient, separation_id: str, stem: str) -> dict[str, Any]:
    response = client.post(f"/separations/{separation_id}/transcriptions/{stem}")
    assert response.status_code == 202
    return dict(client.get(f"/separations/{separation_id}/transcriptions/{stem}").json())


def test_transcribes_the_bass(song: tuple[TestClient, str], transcriber: FakeTranscriber) -> None:
    client, separation_id = song

    body = transcribe(client, separation_id, "bass")

    assert body == {
        "stem": "bass",
        "status": "done",
        "notes": [
            {"start": 0.0, "end": 0.5, "pitch": 28, "name": "E1", "amplitude": 0.8},
            {"start": 0.5, "end": 1.0, "pitch": 28, "name": "E1", "amplitude": 0.4},
        ],
        "error": None,
    }
    assert transcriber.calls == [("input", Instrument.BASS)]


def test_gives_each_guitar_its_own_notes_from_one_transcription(
    song: tuple[TestClient, str], transcriber: FakeTranscriber
) -> None:
    client, separation_id = song

    first = transcribe(client, separation_id, "guitar_1")
    second = transcribe(client, separation_id, "guitar_2")

    assert [note["name"] for note in first["notes"]] == ["A3"]
    assert [note["name"] for note in second["notes"]] == ["E4"]
    assert transcriber.calls == [("input", Instrument.GUITAR)]


def test_transcribes_a_stem_only_once(
    song: tuple[TestClient, str], transcriber: FakeTranscriber
) -> None:
    client, separation_id = song

    transcribe(client, separation_id, "bass")
    transcribe(client, separation_id, "bass")

    assert len(transcriber.calls) == 1


def test_refuses_stems_without_notes_to_transcribe(song: tuple[TestClient, str]) -> None:
    client, separation_id = song

    assert client.post(f"/separations/{separation_id}/transcriptions/drums").status_code == 422


@pytest.mark.parametrize(
    "url",
    [
        "/separations/nope/transcriptions/bass",
        "/separations/{id}/transcriptions/guitar",
    ],
)
def test_cannot_transcribe_what_the_separation_does_not_list(
    song: tuple[TestClient, str], url: str
) -> None:
    client, separation_id = song

    assert client.post(url.format(id=separation_id)).status_code == 404


def test_a_transcription_that_was_never_requested_is_not_found(
    song: tuple[TestClient, str],
) -> None:
    client, separation_id = song

    assert client.get(f"/separations/{separation_id}/transcriptions/bass").status_code == 404


def test_failed_transcription_reports_the_error(tmp_path: Path) -> None:
    client, separation_id = client_for(FailingTranscriber(), tmp_path)

    body = transcribe(client, separation_id, "bass")

    assert body["status"] == "failed"
    assert body["error"] == "no notes today"


def test_downloads_the_notes_as_midi(song: tuple[TestClient, str]) -> None:
    client, separation_id = song
    transcribe(client, separation_id, "guitar_1")

    response = client.get(f"/separations/{separation_id}/transcriptions/guitar_1/midi")

    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/midi"
    assert "guitar_1.mid" in response.headers["content-disposition"]
    notes = pretty_midi.PrettyMIDI(BytesIO(response.content)).instruments[0].notes
    assert [note.pitch for note in notes] == [A3.midi]


def test_no_midi_before_transcribing(song: tuple[TestClient, str]) -> None:
    client, separation_id = song

    assert client.get(f"/separations/{separation_id}/transcriptions/bass/midi").status_code == 404
