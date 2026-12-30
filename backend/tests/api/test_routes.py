from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from amanuensis.api.routes import create_app
from amanuensis.audio.wav import read_wav
from amanuensis.ports import Separator
from amanuensis.services.separation import SeparationService
from amanuensis.services.tabs import TabService
from amanuensis.services.transcription import TranscriptionService
from tests.fakes import FailingSeparator, FakeBeatTracker, FakeSeparator, FakeTranscriber


def client_for(separator: Separator, data_dir: Path) -> TestClient:
    separations = SeparationService(separator, data_dir)
    transcriptions = TranscriptionService(FakeTranscriber(), separations)
    tabs = TabService(FakeBeatTracker(), transcriptions, separations)
    return TestClient(create_app(separations, tabs))


@pytest.fixture
def separator() -> FakeSeparator:
    return FakeSeparator()


@pytest.fixture
def client(separator: FakeSeparator, tmp_path: Path) -> TestClient:
    return client_for(separator, tmp_path)


def upload(client: TestClient, name: str = "song.mp3", content: bytes = b"song") -> str:
    response = client.post("/separations", files={"file": (name, content, "audio/mpeg")})
    assert response.status_code == 202
    assert response.json()["status"] == "queued"
    return str(response.json()["id"])


def test_uploaded_song_is_given_to_the_separator(
    client: TestClient, separator: FakeSeparator
) -> None:
    upload(client, content=b"my song")

    assert separator.received == [b"my song"]


def test_finished_separation_lists_its_stems(client: TestClient) -> None:
    separation_id = upload(client)

    response = client.get(f"/separations/{separation_id}")

    assert response.json() == {
        "id": separation_id,
        "status": "done",
        "stems": ["drums", "guitar"],
        "background": None,
        "error": None,
    }


def test_serves_stem_audio(client: TestClient, tmp_path: Path) -> None:
    separation_id = upload(client)

    response = client.get(f"/separations/{separation_id}/stems/guitar")

    stem_file = tmp_path / "separations" / separation_id / "stems" / "guitar.wav"
    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/wav"
    assert response.content == stem_file.read_bytes()


def test_the_upload_is_gone_once_it_is_separated(client: TestClient, tmp_path: Path) -> None:
    separation_id = upload(client)

    assert not list(tmp_path.rglob("input*"))
    assert client.get(f"/separations/{separation_id}/stems/guitar").status_code == 200


def test_the_upload_is_gone_when_the_separation_fails(tmp_path: Path) -> None:
    upload(client_for(FailingSeparator(), tmp_path))

    assert not list(tmp_path.rglob("input*"))


def test_no_song_outlives_the_app(client: TestClient, tmp_path: Path) -> None:
    with client:
        upload(client)
        assert list(tmp_path.rglob("*.wav"))

    assert not list(tmp_path.iterdir())


def test_songs_left_by_a_crash_are_deleted_at_the_start(client: TestClient, tmp_path: Path) -> None:
    upload(client)

    with client:
        assert not list(tmp_path.iterdir())


def test_silent_stems_are_hidden(tmp_path: Path) -> None:
    separator = FakeSeparator({"drums": 0.5, "piano": 0.0, "guitar": 0.5, "vocals": 0.001})
    client = client_for(separator, tmp_path)
    separation_id = upload(client)

    body = client.get(f"/separations/{separation_id}").json()

    assert body["stems"] == ["drums", "guitar"]
    assert client.get(f"/separations/{separation_id}/stems/piano").status_code == 404


def test_hidden_stems_play_together_as_a_background_track(tmp_path: Path) -> None:
    separator = FakeSeparator({"drums": 0.5, "piano": 0.001, "guitar": 0.5, "other": 0.002})
    client = client_for(separator, tmp_path)
    separation_id = upload(client)

    body = client.get(f"/separations/{separation_id}").json()
    response = client.get(f"/separations/{separation_id}/stems/background")

    stems_dir = tmp_path / "separations" / separation_id / "stems"
    expected = read_wav(stems_dir / "piano.wav")[1] + read_wav(stems_dir / "other.wav")[1]
    assert body["background"] == "background"
    assert response.status_code == 200
    assert np.allclose(read_wav(stems_dir / "background.wav")[1], expected, atol=1e-4)


def test_each_upload_gets_its_own_separation(client: TestClient) -> None:
    assert upload(client) != upload(client)


def test_failed_separation_reports_the_error(tmp_path: Path) -> None:
    client = client_for(FailingSeparator(), tmp_path)
    separation_id = upload(client)

    body = client.get(f"/separations/{separation_id}").json()

    assert body["status"] == "failed"
    assert body["error"] == "model exploded"
    assert body["stems"] == []


def test_unknown_separation_is_not_found(client: TestClient) -> None:
    assert client.get("/separations/nope").status_code == 404


@pytest.mark.parametrize("stem", ["piano", "..%2F..%2Fsecret"])
def test_unknown_stem_is_not_found(client: TestClient, stem: str) -> None:
    separation_id = upload(client)

    assert client.get(f"/separations/{separation_id}/stems/{stem}").status_code == 404


def test_upload_without_file_is_rejected(client: TestClient) -> None:
    assert client.post("/separations").status_code == 422
