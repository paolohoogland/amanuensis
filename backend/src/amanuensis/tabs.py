from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from amanuensis.bar_grid import BarGrid, bar_grid
from amanuensis.domain.beat_scores import BeatScores
from amanuensis.domain.instrument import Instrument
from amanuensis.score import Score, write_score
from amanuensis.separation import SeparationService, Status
from amanuensis.transcription import INSTRUMENTS, TranscriptionService
from amanuensis.tuning_choice import TUNINGS, TuningName, likely_tuning


class BeatTracker(Protocol):
    def track(self, audio: Path) -> BeatScores: ...


@dataclass(frozen=True)
class WrittenTab:
    score: Score
    tuning: TuningName


@dataclass(frozen=True)
class TabState:
    stem: str
    status: Status
    error: str | None = None
    tab: WrittenTab | None = None


class TabService:
    def __init__(
        self,
        beat_tracker: BeatTracker,
        transcriptions: TranscriptionService,
        separations: SeparationService,
    ) -> None:
        self._beat_tracker = beat_tracker
        self._transcriptions = transcriptions
        self._separations = separations
        self._grids: dict[str, BarGrid] = {}
        self._errors: dict[str, str] = {}

    def run(self, separation_id: str) -> None:
        source = self._separations.source_path(separation_id)
        stems = self._stems(separation_id)
        if source is None or not stems:
            return
        try:
            self._grids[separation_id] = bar_grid(self._beat_tracker.track(source))
        except Exception as error:
            self._errors[separation_id] = str(error)
            return
        for stem in stems:
            self._transcriptions.submit(separation_id, stem)
            self._transcriptions.run(separation_id, stem)

    def get(
        self, separation_id: str, stem: str, tuning: TuningName | None = None
    ) -> TabState | None:
        if stem not in self._stems(separation_id):
            return None
        if separation_id in self._errors:
            return TabState(stem, Status.FAILED, self._errors[separation_id])
        grid = self._grids.get(separation_id)
        transcription = self._transcriptions.get(separation_id, stem)
        if grid is None or transcription is None:
            return TabState(stem, Status.QUEUED)
        if transcription.status is not Status.DONE:
            return TabState(stem, transcription.status, transcription.error)
        name = tuning or likely_tuning(transcription.notes, transcription.instrument)
        score = write_score(transcription.notes, grid, TUNINGS[transcription.instrument][name])
        return TabState(stem, Status.DONE, tab=WrittenTab(score, name))

    def _stems(self, separation_id: str) -> list[str]:
        separation = self._separations.get(separation_id)
        stems = separation.stems if separation else []
        return sorted(
            (stem for stem in stems if self._transcriptions.can_transcribe(stem)),
            key=lambda stem: INSTRUMENTS[stem] is Instrument.BASS,
        )
