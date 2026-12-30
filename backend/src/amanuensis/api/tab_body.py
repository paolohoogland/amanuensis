from pydantic import BaseModel

from amanuensis.domain.status import Status
from amanuensis.services.tabs import TabState, WrittenTab
from amanuensis.tablature.score import Bar, Event
from amanuensis.tablature.tuning_choice import TuningName


class PositionBody(BaseModel):
    string: int
    fret: int


class EventBody(BaseModel):
    slots: int
    tied: bool
    notes: list[PositionBody]

    @classmethod
    def of(cls, event: Event) -> "EventBody":
        positions = [played.position for played in event.notes]
        return cls(
            slots=event.slots,
            tied=event.tied,
            notes=[PositionBody(string=place.string, fret=place.fret) for place in positions],
        )


class BarBody(BaseModel):
    start: float
    beats: int
    tempo: float
    events: list[EventBody]

    @classmethod
    def of(cls, bar: Bar) -> "BarBody":
        return cls(
            start=bar.start,
            beats=bar.beats,
            tempo=bar.tempo,
            events=[EventBody.of(event) for event in bar.events],
        )


class UnplayableBody(BaseModel):
    start: float
    name: str


class ScoreBody(BaseModel):
    tuning: TuningName
    strings: list[str]
    bars: list[BarBody]
    unplayable: list[UnplayableBody]

    @classmethod
    def of(cls, tab: WrittenTab) -> "ScoreBody":
        score = tab.score
        return cls(
            tuning=tab.tuning,
            strings=[pitch.name for pitch in score.tuning.strings],
            bars=[BarBody.of(bar) for bar in score.bars],
            unplayable=[
                UnplayableBody(start=note.start, name=note.pitch.name) for note in score.unplayable
            ],
        )


class TabBody(BaseModel):
    stem: str
    status: Status
    error: str | None
    tab: ScoreBody | None

    @classmethod
    def of(cls, state: TabState) -> "TabBody":
        return cls(
            stem=state.stem,
            status=state.status,
            error=state.error,
            tab=ScoreBody.of(state.tab) if state.tab else None,
        )
