from io import BytesIO
from pathlib import Path

from amanuensis.separation import SeparationService
from tests.fakes import FakeSeparator


def separated(tmp_path: Path, amplitudes: dict[str, float]) -> tuple[SeparationService, str]:
    service = SeparationService(FakeSeparator(amplitudes), tmp_path)
    separation_id = service.submit("song.mp3", BytesIO(b"song")).id
    service.run(separation_id)
    return service, separation_id


def test_finds_the_audio_of_a_listed_stem(tmp_path: Path) -> None:
    service, separation_id = separated(tmp_path, {"guitar": 0.5})

    path = service.audio_path(separation_id, "guitar")

    assert path is not None
    assert path.name == "guitar.wav"
    assert path.exists()


def test_finds_the_audio_of_a_stem_that_is_not_listed(tmp_path: Path) -> None:
    service, separation_id = separated(tmp_path, {"guitar": 0.5, "piano": 0.0})

    assert service.stem_path(separation_id, "piano") is None
    assert service.audio_path(separation_id, "piano") is not None


def test_has_no_audio_for_unknown_stems_or_separations(tmp_path: Path) -> None:
    service, separation_id = separated(tmp_path, {"guitar": 0.5})

    assert service.audio_path(separation_id, "banjo") is None
    assert service.audio_path("nope", "guitar") is None


def test_has_no_audio_before_the_separation_is_done(tmp_path: Path) -> None:
    service = SeparationService(FakeSeparator(), tmp_path)
    separation_id = service.submit("song.mp3", BytesIO(b"song")).id

    assert service.audio_path(separation_id, "guitar") is None


def test_finds_the_original_song(tmp_path: Path) -> None:
    service, separation_id = separated(tmp_path, {"guitar": 0.5})

    path = service.source_path(separation_id)

    assert path is not None
    assert path.read_bytes() == b"song"


def test_has_no_original_song_for_unknown_separations(tmp_path: Path) -> None:
    service, _ = separated(tmp_path, {"guitar": 0.5})

    assert service.source_path("nope") is None
