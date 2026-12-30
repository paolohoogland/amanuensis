import shutil
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from threading import Lock
from typing import BinaryIO
from uuid import uuid4

from amanuensis.audio.stem_levels import audible_stems, wav_energy
from amanuensis.audio.wav import mix_wavs
from amanuensis.domain.status import UNFINISHED, Status
from amanuensis.ports import Separator

BACKGROUND = "background"


@dataclass
class Separation:
    id: str
    status: Status = Status.QUEUED
    stems: list[str] = field(default_factory=list)
    background: str | None = None
    error: str | None = None


class SeparationService:
    def __init__(
        self,
        separator: Separator,
        data_dir: Path,
        new_id: Callable[[], str] = lambda: uuid4().hex,
        silence_threshold_db: float = -30.0,
        kept: int = 1,
    ) -> None:
        self._separator = separator
        self._root = data_dir / "separations"
        self._new_id = new_id
        self._silence_threshold_db = silence_threshold_db
        self._kept = kept
        self._separations: dict[str, Separation] = {}
        self._uploads: dict[str, Path] = {}
        self._one_at_a_time = Lock()

    def submit(self, filename: str, content: BinaryIO) -> Separation:
        separation = Separation(self._new_id())
        folder = self._root / separation.id
        with self._one_at_a_time:
            folder.mkdir(parents=True)
            upload = folder / f"input{Path(filename).suffix.lower()}"
            with upload.open("wb") as target:
                shutil.copyfileobj(content, target)
            self._uploads[separation.id] = upload
            self._separations[separation.id] = separation
            self._delete_old_songs()
        return separation

    def run(self, separation_id: str) -> None:
        separation = self._separations[separation_id]
        separation.status = Status.RUNNING
        stems_dir = self._stems_dir(separation_id)
        stems_dir.mkdir()
        try:
            stems = self._separator.separate(self._uploads[separation_id], stems_dir)
            energies = {stem: wav_energy(self._stem_file(separation_id, stem)) for stem in stems}
            separation.stems = audible_stems(energies, self._silence_threshold_db)
            self._mix_background(separation, [s for s in stems if s not in separation.stems])
            separation.status = Status.DONE
        except Exception as error:
            separation.error = str(error)
            separation.status = Status.FAILED

    def get(self, separation_id: str) -> Separation | None:
        return self._separations.get(separation_id)

    def source_path(self, separation_id: str) -> Path | None:
        return self._uploads.get(separation_id)

    def stem_path(self, separation_id: str, stem: str) -> Path | None:
        separation = self.get(separation_id)
        if separation is None or stem not in [*separation.stems, separation.background]:
            return None
        return self._stem_file(separation_id, stem)

    def audio_path(self, separation_id: str, stem: str) -> Path | None:
        separation = self.get(separation_id)
        if separation is None or separation.status is not Status.DONE:
            return None
        path = self._stem_file(separation_id, stem)
        return path if path.exists() else None

    def discard_upload(self, separation_id: str) -> None:
        self._uploads.pop(separation_id).unlink(missing_ok=True)

    def delete_all(self) -> None:
        self._separations.clear()
        self._uploads.clear()
        shutil.rmtree(self._root, ignore_errors=True)

    def _delete_old_songs(self) -> None:
        newest = list(self._separations)[-self._kept :]
        self._separations = {
            name: separation
            for name, separation in self._separations.items()
            if name in newest or separation.status in UNFINISHED
        }
        for folder in self._root.iterdir():
            if folder.is_dir() and folder.name not in self._separations:
                shutil.rmtree(folder, ignore_errors=True)

    def _mix_background(self, separation: Separation, hidden: list[str]) -> None:
        if not hidden:
            return
        files = [self._stem_file(separation.id, stem) for stem in hidden]
        mix_wavs(files, self._stem_file(separation.id, BACKGROUND))
        separation.background = BACKGROUND

    def _stems_dir(self, separation_id: str) -> Path:
        return self._root / separation_id / "stems"

    def _stem_file(self, separation_id: str, stem: str) -> Path:
        return self._stems_dir(separation_id) / f"{stem}.wav"
