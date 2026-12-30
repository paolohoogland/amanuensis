from io import BytesIO
from pathlib import Path
from threading import Thread

from amanuensis.services.separation import SeparationService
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


def songs_on_disk(data_dir: Path) -> set[str]:
    return {folder.name for folder in (data_dir / "separations").iterdir()}


def test_keeps_only_the_newest_songs(tmp_path: Path) -> None:
    service = SeparationService(FakeSeparator(), tmp_path, kept=2)
    ids = []
    for _ in range(3):
        ids.append(service.submit("song.mp3", BytesIO(b"song")).id)
        service.run(ids[-1])

    assert service.get(ids[0]) is None
    assert service.get(ids[1]) is not None
    assert songs_on_disk(tmp_path) == set(ids[1:])


def test_keeps_only_the_current_song(tmp_path: Path) -> None:
    service, first = separated(tmp_path, {"guitar": 0.5})

    current = service.submit("song.mp3", BytesIO(b"song")).id

    assert service.get(first) is None
    assert songs_on_disk(tmp_path) == {current}


def test_discards_the_upload_and_keeps_the_stems(tmp_path: Path) -> None:
    service, separation_id = separated(tmp_path, {"guitar": 0.5})

    service.discard_upload(separation_id)

    assert service.source_path(separation_id) is None
    assert service.stem_path(separation_id, "guitar") is not None
    assert not list(tmp_path.rglob("input*"))


def test_discards_the_upload_of_a_song_that_is_already_deleted(tmp_path: Path) -> None:
    service, first = separated(tmp_path, {"guitar": 0.5})
    service.submit("song.mp3", BytesIO(b"song"))

    service.discard_upload(first)

    assert service.source_path(first) is None


def test_deletes_every_song_and_nothing_else(tmp_path: Path) -> None:
    (tmp_path / "other.txt").touch()
    service, separation_id = separated(tmp_path, {"guitar": 0.5})

    service.delete_all()

    assert service.get(separation_id) is None
    assert [path.name for path in tmp_path.iterdir()] == ["other.txt"]


def test_never_deletes_a_song_that_is_not_separated_yet(tmp_path: Path) -> None:
    service = SeparationService(FakeSeparator(), tmp_path, kept=1)
    waiting = service.submit("song.mp3", BytesIO(b"song")).id

    newest = service.submit("song.mp3", BytesIO(b"song")).id
    service.run(waiting)

    assert service.audio_path(waiting, "guitar") is not None
    assert songs_on_disk(tmp_path) == {waiting, newest}


def test_deletes_songs_left_by_an_earlier_run(tmp_path: Path) -> None:
    separated(tmp_path, {"guitar": 0.5})

    _, newest = separated(tmp_path, {"guitar": 0.5})

    assert songs_on_disk(tmp_path) == {newest}


def test_keeps_a_song_that_is_still_being_uploaded(tmp_path: Path) -> None:
    service = SeparationService(FakeSeparator(), tmp_path)
    other = Thread(target=lambda: service.submit("song.mp3", BytesIO(b"song")))

    class SlowUpload(BytesIO):
        def read(self, size: int | None = -1) -> bytes:
            if other.ident is None:
                other.start()
                other.join(timeout=0.2)
            return super().read(size)

    slow = service.submit("song.mp3", SlowUpload(b"song")).id
    other.join()

    assert slow in songs_on_disk(tmp_path)
    assert len(songs_on_disk(tmp_path)) == 2
