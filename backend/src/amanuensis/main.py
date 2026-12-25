import os
from pathlib import Path

from fastapi import FastAPI

from amanuensis.adapters.beat_this_tracker import BeatThisTracker
from amanuensis.adapters.demucs_separator import detect_devices
from amanuensis.adapters.roformer_separator import RoformerSeparator
from amanuensis.adapters.specialist_transcriber import SpecialistTranscriber
from amanuensis.api import create_app
from amanuensis.device import resolve_device
from amanuensis.guitar_split import GuitarSplitter
from amanuensis.separation import SeparationService
from amanuensis.tabs import TabService
from amanuensis.transcription import TranscriptionService


def build_app() -> FastAPI:
    device = resolve_device(detect_devices(), os.environ.get("AMANUENSIS_DEVICE"))
    data_dir = Path(os.environ.get("AMANUENSIS_DATA_DIR", "data"))
    separations = SeparationService(GuitarSplitter(RoformerSeparator(device)), data_dir)
    transcriptions = TranscriptionService(SpecialistTranscriber(device), separations)
    tabs = TabService(BeatThisTracker(device), transcriptions, separations)
    return create_app(separations, tabs)
