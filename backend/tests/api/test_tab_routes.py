from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from amanuensis.api.routes import create_app
from amanuensis.domain.beat_scores import BeatScores
from amanuensis.domain.instrument import Instrument
from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch
from amanuensis.domain.status import Status
from amanuensis.ports import BeatTracker, Transcriber
from amanuensis.services.separation import SeparationService
from amanuensis.services.tabs import TabService
from amanuensis.services.transcription import TranscriptionService
from tests.fakes import (
    FailingBeatTracker,
    FailingTranscriber,
    FakeBeatTracker,
    FakeSeparator,
    FakeTranscriber,
)

STEMS = {"drums": 0.3, "bass": 0.3, "guitar": 0.3}
NOTES = {
    Instrument.GUITAR: [
        Note(0.0, 0.5, Pitch.from_name("E2"), 0.8),
        Note(1.0, 2.0, Pitch.from_name("E4"), 0.8),
    ],
    Instrument.BASS: [Note(0.0, 2.0, Pitch.from_name("D1"), 0.8)],
}


class Studio:
    def __init__(
        self,
        folder: Path,
        transcriber: Transcriber | None = None,
        beat_tracker: BeatTracker | None = None,
        stems: dict[str, float] = STEMS,
    ) -> None:
        self.separations = SeparationService(FakeSeparator(stems), folder)
        self.transcriptions = TranscriptionService(
            transcriber or FakeTranscriber(NOTES), self.separations
        )
        self.beat_tracker = beat_tracker or FakeBeatTracker()
        self.tabs = TabService(self.beat_tracker, self.transcriptions, self.separations)
        self.client = TestClient(create_app(self.separations, self.tabs))

    def upload(self) -> str:
        response = self.client.post("/separations", files={"file": ("a.wav", b"a", "audio/wav")})
        return str(response.json()["id"])

    def ask(self, song: str, stem: str) -> dict[str, Any]:
        response = self.client.post(f"/separations/{song}/tabs/{stem}")
        assert response.status_code == 202
        return dict(response.json())

    def tab(self, song: str, stem: str, query: str = "") -> dict[str, Any]:
        response = self.client.get(f"/separations/{song}/tabs/{stem}{query}")
        assert response.status_code == 200
        return dict(response.json())

    def written(self, stem: str, query: str = "") -> dict[str, Any]:
        song = self.upload()
        self.ask(song, stem)
        return self.tab(song, stem, query)


def test_a_tab_is_written_when_asked(tmp_path: Path) -> None:
    studio = Studio(tmp_path)

    assert studio.written("guitar") == {
        "stem": "guitar",
        "status": "done",
        "error": None,
        "tab": {
            "tuning": "standard",
            "strings": ["E4", "B3", "G3", "D3", "A2", "E2"],
            "bars": [
                {
                    "start": 0.0,
                    "beats": 4,
                    "tempo": 120.0,
                    "events": [
                        {"slots": 4, "tied": False, "notes": [{"string": 6, "fret": 0}]},
                        {"slots": 4, "tied": False, "notes": []},
                        {"slots": 8, "tied": False, "notes": [{"string": 1, "fret": 0}]},
                    ],
                }
            ],
            "unplayable": [],
        },
    }


def test_the_bass_gets_a_four_string_tab_in_its_own_tuning(tmp_path: Path) -> None:
    studio = Studio(tmp_path)

    tab = studio.written("bass")["tab"]

    assert (tab["tuning"], tab["strings"]) == ("drop-d", ["G2", "D2", "A1", "D1"])
    assert tab["bars"][0]["events"][0]["notes"] == [{"string": 4, "fret": 0}]


def test_the_tuning_can_be_changed(tmp_path: Path) -> None:
    studio = Studio(tmp_path)

    tab = studio.written("guitar", "?tuning=drop-d")["tab"]

    assert tab["tuning"] == "drop-d"
    assert tab["bars"][0]["events"][0]["notes"] == [{"string": 6, "fret": 2}]


def test_notes_out_of_reach_are_reported(tmp_path: Path) -> None:
    studio = Studio(tmp_path)

    tab = studio.written("bass", "?tuning=standard")["tab"]

    assert tab["unplayable"] == [{"start": 0.0, "name": "D1"}]


def test_an_unknown_tuning_is_refused(tmp_path: Path) -> None:
    studio = Studio(tmp_path)
    song = studio.upload()

    assert studio.client.get(f"/separations/{song}/tabs/guitar?tuning=banjo").status_code == 422


@pytest.mark.parametrize("method", ["GET", "POST"])
@pytest.mark.parametrize("url", ["/separations/nope/tabs/guitar", "/separations/{id}/tabs/drums"])
def test_only_guitars_and_bass_have_tabs(tmp_path: Path, method: str, url: str) -> None:
    studio = Studio(tmp_path)

    assert studio.client.request(method, url.format(id=studio.upload())).status_code == 404


def test_nothing_is_written_until_it_is_asked_for(tmp_path: Path) -> None:
    transcriber = FakeTranscriber(NOTES)
    studio = Studio(tmp_path, transcriber)

    song = studio.upload()

    for stem in ("guitar", "bass"):
        assert studio.tab(song, stem) == {
            "stem": stem,
            "status": "idle",
            "error": None,
            "tab": None,
        }
    assert transcriber.calls == []


def test_only_the_tab_that_is_asked_for_is_written(tmp_path: Path) -> None:
    transcriber = FakeTranscriber(NOTES)
    studio = Studio(tmp_path, transcriber)
    song = studio.upload()

    assert studio.ask(song, "bass")["status"] == "queued"

    assert studio.tab(song, "bass")["status"] == "done"
    assert studio.tab(song, "guitar")["status"] == "idle"
    assert studio.ask(song, "bass")["status"] == "done"
    assert [instrument for _, instrument in transcriber.calls] == [Instrument.BASS]


def test_beats_are_tracked_once_on_the_whole_song(tmp_path: Path) -> None:
    tracker = FakeBeatTracker()
    studio = Studio(tmp_path, beat_tracker=tracker)
    song = studio.upload()
    studio.ask(song, "guitar")
    studio.ask(song, "bass")

    assert tracker.calls == ["input"]


def test_a_song_without_guitar_or_bass_is_not_analysed(tmp_path: Path) -> None:
    tracker = FakeBeatTracker()
    Studio(tmp_path, beat_tracker=tracker, stems={"drums": 0.3}).upload()

    assert tracker.calls == []


@pytest.mark.parametrize(
    ("transcriber", "beat_tracker", "error"),
    [
        (FailingTranscriber(), None, "no notes today"),
        (None, FailingBeatTracker(), "no beats today"),
    ],
)
def test_a_failed_tab_reports_the_error(
    tmp_path: Path, transcriber: Transcriber | None, beat_tracker: BeatTracker | None, error: str
) -> None:
    studio = Studio(tmp_path, transcriber, beat_tracker)

    body = studio.written("guitar")

    assert body == {"stem": "guitar", "status": "failed", "error": error, "tab": None}


def test_a_tab_waits_until_the_beats_are_known(tmp_path: Path) -> None:
    seen: list[Status] = []

    class WatchingBeatTracker(FakeBeatTracker):
        def track(self, audio: Path) -> BeatScores:
            song = audio.parent.name
            studio.ask(song, "guitar")
            state = studio.tabs.get(song, "guitar")
            assert state is not None
            seen.append(state.status)
            return super().track(audio)

    studio = Studio(tmp_path, beat_tracker=WatchingBeatTracker())
    song = studio.upload()

    assert seen == [Status.QUEUED]
    assert studio.tab(song, "guitar")["status"] == "done"
