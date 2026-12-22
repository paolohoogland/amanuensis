from fastapi import BackgroundTasks, FastAPI, HTTPException, UploadFile, status
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from amanuensis.domain.note import Note
from amanuensis.midi_export import to_midi
from amanuensis.separation import Separation, SeparationService, Status
from amanuensis.tab_body import TabBody
from amanuensis.tabs import TabService
from amanuensis.transcription import Transcription, TranscriptionService
from amanuensis.tuning_choice import TuningName


class NoteBody(BaseModel):
    start: float
    end: float
    pitch: int
    name: str
    amplitude: float

    @classmethod
    def of(cls, note: Note) -> "NoteBody":
        return cls(
            start=note.start,
            end=note.end,
            pitch=note.pitch.midi,
            name=note.pitch.name,
            amplitude=note.amplitude,
        )


class TranscriptionBody(BaseModel):
    stem: str
    status: Status
    notes: list[NoteBody]
    error: str | None

    @classmethod
    def of(cls, transcription: Transcription) -> "TranscriptionBody":
        return cls(
            stem=transcription.stem,
            status=transcription.status,
            notes=[NoteBody.of(note) for note in transcription.notes],
            error=transcription.error,
        )


def create_app(
    separations: SeparationService, transcriptions: TranscriptionService, tabs: TabService
) -> FastAPI:
    app = FastAPI(title="Amanuensis")

    @app.post("/separations", status_code=status.HTTP_202_ACCEPTED)
    def create_separation(file: UploadFile, background: BackgroundTasks) -> Separation:
        separation = separations.submit(file.filename or "", file.file)
        background.add_task(separations.run, separation.id)
        background.add_task(tabs.run, separation.id)
        return separation

    @app.get("/separations/{separation_id}")
    def get_separation(separation_id: str) -> Separation:
        separation = separations.get(separation_id)
        if separation is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown separation")
        return separation

    @app.get("/separations/{separation_id}/stems/{stem}")
    def get_stem(separation_id: str, stem: str) -> FileResponse:
        path = separations.stem_path(separation_id, stem)
        if path is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown stem")
        return FileResponse(path, media_type="audio/wav")

    @app.get("/separations/{separation_id}/tabs/{stem}")
    def get_tab(separation_id: str, stem: str, tuning: TuningName | None = None) -> TabBody:
        state = tabs.get(separation_id, stem, tuning)
        if state is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown separation or stem")
        return TabBody.of(state)

    @app.post(
        "/separations/{separation_id}/transcriptions/{stem}",
        status_code=status.HTTP_202_ACCEPTED,
    )
    def create_transcription(
        separation_id: str, stem: str, background: BackgroundTasks
    ) -> TranscriptionBody:
        if not transcriptions.can_transcribe(stem):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Stem has no notes")
        transcription = transcriptions.submit(separation_id, stem)
        if transcription is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown separation or stem")
        background.add_task(transcriptions.run, separation_id, stem)
        return TranscriptionBody.of(transcription)

    @app.get("/separations/{separation_id}/transcriptions/{stem}")
    def get_transcription(separation_id: str, stem: str) -> TranscriptionBody:
        return TranscriptionBody.of(find_transcription(separation_id, stem))

    @app.get("/separations/{separation_id}/transcriptions/{stem}/midi")
    def get_midi(separation_id: str, stem: str) -> Response:
        transcription = find_transcription(separation_id, stem)
        if transcription.status is not Status.DONE:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Transcription not finished")
        return Response(
            to_midi(transcription.notes, transcription.instrument),
            media_type="audio/midi",
            headers={"Content-Disposition": f'attachment; filename="{stem}.mid"'},
        )

    def find_transcription(separation_id: str, stem: str) -> Transcription:
        transcription = transcriptions.get(separation_id, stem)
        if transcription is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown transcription")
        return transcription

    return app
