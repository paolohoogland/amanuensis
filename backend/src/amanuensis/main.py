import os
from pathlib import Path
from tempfile import gettempdir

from fastapi import FastAPI

from amanuensis.adapters.beat_this_tracker import BeatThisTracker
from amanuensis.adapters.roformer_separator import RoformerSeparator
from amanuensis.adapters.specialist_transcriber import SpecialistTranscriber
from amanuensis.adapters.torch_devices import detect_devices
from amanuensis.api.routes import create_app
from amanuensis.device import resolve_device
from amanuensis.guitars.split import GuitarSplitter
from amanuensis.services.separation import SeparationService
from amanuensis.services.tabs import TabService
from amanuensis.services.transcription import TranscriptionService


def build_app() -> FastAPI:
    device = resolve_device(detect_devices(), os.environ.get("AMANUENSIS_DEVICE"))
    data_dir = Path(os.environ.get("AMANUENSIS_DATA_DIR", Path(gettempdir()) / "amanuensis"))
    separations = SeparationService(GuitarSplitter(RoformerSeparator(device)), data_dir)
    transcriptions = TranscriptionService(SpecialistTranscriber(device), separations)
    tabs = TabService(BeatThisTracker(device), transcriptions, separations)
    return create_app(separations, tabs)
