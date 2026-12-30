from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from time import sleep

import pytest

from amanuensis.domain.instrument import Instrument
from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch
from amanuensis.domain.status import Status
from amanuensis.ports import Transcriber
from amanuensis.services.separation import SeparationService
from amanuensis.services.transcription import TranscriptionService
from tests.fakes import FailingTranscriber, FakeSeparator, FakeTranscriber

STEMS = {"drums": 0.3, "bass": 0.3, "guitar_1": 0.3, "guitar_2": 0.3, "guitar_3": 0.3}
NOTES = {
    Instrument.BASS: [Note(0.0, 0.5, Pitch.from_name("E1"), 0.8)],
    Instrument.GUITAR: [Note(0.0, 1.0, Pitch.from_name("A3"), 0.6)],
}


def service_for(transcriber: Transcriber, folder: Path) -> tuple[TranscriptionService, str]:
    separations = SeparationService(FakeSeparator(STEMS), folder)
    song = separations.submit("song.wav", BytesIO(b"song")).id
    separations.run(song)
    return TranscriptionService(transcriber, separations), song


def transcribe(service: TranscriptionService, song: str, stem: str) -> None:
    service.submit(song, stem)
    service.run(song, stem)


@pytest.mark.parametrize(
    ("stem", "instrument"),
    [("guitar_2", Instrument.GUITAR), ("guitar_3", Instrument.GUITAR), ("bass", Instrument.BASS)],
)
def test_every_stem_is_heard_alone(tmp_path: Path, stem: str, instrument: Instrument) -> None:
    transcriber = FakeTranscriber(NOTES)
    service, song = service_for(transcriber, tmp_path)

    transcribe(service, song, stem)

    transcription = service.get(song, stem)
    assert transcription is not None
    assert (transcription.status, transcription.notes) == (Status.DONE, NOTES[instrument])
    assert transcriber.calls == [(stem, instrument)]


def test_a_stem_is_transcribed_only_once(tmp_path: Path) -> None:
    transcriber = FakeTranscriber(NOTES)
    service, song = service_for(transcriber, tmp_path)

    transcribe(service, song, "bass")
    transcribe(service, song, "bass")

    assert len(transcriber.calls) == 1


@pytest.mark.parametrize("stem", ["drums", "guitar", "kazoo"])
def test_only_listed_guitars_and_bass_can_be_transcribed(tmp_path: Path, stem: str) -> None:
    service, song = service_for(FakeTranscriber(NOTES), tmp_path)

    assert service.submit(song, stem) is None
    assert service.get(song, stem) is None


def test_a_failed_transcription_keeps_the_error(tmp_path: Path) -> None:
    service, song = service_for(FailingTranscriber(), tmp_path)

    transcribe(service, song, "bass")

    transcription = service.get(song, "bass")
    assert transcription is not None
    assert (transcription.status, transcription.error) == (Status.FAILED, "no notes today")


def test_stems_are_transcribed_one_at_a_time(tmp_path: Path) -> None:
    class BusyTranscriber(FakeTranscriber):
        running = 0
        most = 0

        def transcribe(self, audio: Path, instrument: Instrument) -> list[Note]:
            self.running += 1
            self.most = max(self.most, self.running)
            sleep(0.05)
            self.running -= 1
            return super().transcribe(audio, instrument)

    transcriber = BusyTranscriber(NOTES)
    service, song = service_for(transcriber, tmp_path)

    with ThreadPoolExecutor() as pool:
        list(pool.map(lambda stem: transcribe(service, song, stem), ["guitar_1", "bass", "bass"]))

    assert transcriber.most == 1
    assert len(transcriber.calls) == 2
