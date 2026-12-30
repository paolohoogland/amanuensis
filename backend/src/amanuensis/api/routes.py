from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, FastAPI, HTTPException, UploadFile, status
from fastapi.responses import FileResponse

from amanuensis.api.tab_body import TabBody
from amanuensis.services.separation import Separation, SeparationService
from amanuensis.services.tabs import TabService
from amanuensis.tablature.tuning_choice import TuningName


def create_app(separations: SeparationService, tabs: TabService) -> FastAPI:
    @asynccontextmanager
    async def songs_only_while_running(_: FastAPI) -> AsyncIterator[None]:
        separations.delete_all()
        yield
        separations.delete_all()

    app = FastAPI(title="Amanuensis", lifespan=songs_only_while_running)

    @app.post("/separations", status_code=status.HTTP_202_ACCEPTED)
    def create_separation(file: UploadFile, background: BackgroundTasks) -> Separation:
        separation = separations.submit(file.filename or "", file.file)
        background.add_task(separations.run, separation.id)
        background.add_task(tabs.run, separation.id)
        background.add_task(separations.discard_upload, separation.id)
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

    @app.post("/separations/{separation_id}/tabs/{stem}", status_code=status.HTTP_202_ACCEPTED)
    def ask_tab(separation_id: str, stem: str, background: BackgroundTasks) -> TabBody:
        state = tabs.ask(separation_id, stem)
        if state is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown separation or stem")
        background.add_task(tabs.write, separation_id, stem)
        return TabBody.of(state)

    return app
