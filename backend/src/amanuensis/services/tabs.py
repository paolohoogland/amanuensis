from dataclasses import dataclass

from amanuensis.bars.grid import BarGrid, bar_grid
from amanuensis.domain.status import Status
from amanuensis.domain.stems import instrument_of
from amanuensis.ports import BeatTracker
from amanuensis.services.separation import SeparationService
from amanuensis.services.transcription import TranscriptionService
from amanuensis.tablature.score import Score, write_score
from amanuensis.tablature.tuning_choice import TUNINGS, TuningName, likely_tuning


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
        if source is None or not self._stems(separation_id):
            return
        try:
            self._grids[separation_id] = bar_grid(self._beat_tracker.track(source))
        except Exception as error:
            self._errors[separation_id] = str(error)

    def ask(self, separation_id: str, stem: str) -> TabState | None:
        self._transcriptions.submit(separation_id, stem)
        return self.get(separation_id, stem)

    def write(self, separation_id: str, stem: str) -> None:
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
        if transcription is None:
            return TabState(stem, Status.IDLE)
        if grid is None:
            return TabState(stem, Status.QUEUED)
        if transcription.status is not Status.DONE:
            return TabState(stem, transcription.status, transcription.error)
        name = tuning or likely_tuning(transcription.notes, transcription.instrument)
        score = write_score(transcription.notes, grid, TUNINGS[transcription.instrument][name])
        return TabState(stem, Status.DONE, tab=WrittenTab(score, name))

    def _stems(self, separation_id: str) -> list[str]:
        separation = self._separations.get(separation_id)
        stems = separation.stems if separation else []
        return [stem for stem in stems if instrument_of(stem) is not None]
