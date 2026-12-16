import os
from pathlib import Path

from fastapi import FastAPI

from amanuensis.adapters.demucs_separator import DemucsSeparator, detect_devices
from amanuensis.adapters.muscriptor_transcriber import MuscriptorTranscriber
from amanuensis.api import create_app
from amanuensis.device import resolve_device
from amanuensis.guitar_split import GuitarSplitter
from amanuensis.separation import SeparationService
from amanuensis.transcription import TranscriptionService


def build_app() -> FastAPI:
    device = resolve_device(detect_devices(), os.environ.get("AMANUENSIS_DEVICE"))
    data_dir = Path(os.environ.get("AMANUENSIS_DATA_DIR", "data"))
    separations = SeparationService(GuitarSplitter(DemucsSeparator(device)), data_dir)
    transcriptions = TranscriptionService(MuscriptorTranscriber(device), separations)
    return create_app(separations, transcriptions)
