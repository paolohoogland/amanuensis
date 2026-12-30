from collections.abc import Callable
from dataclasses import dataclass
from math import gcd
from pathlib import Path
from threading import Lock
from typing import Any

import numpy as np
import torch
from huggingface_hub import hf_hub_download
from piano_transcription_inference.models import Regress_onset_offset_frame_velocity_CRNN
from piano_transcription_inference.utilities import RegressionPostProcessor
from scipy.signal import resample_poly
from torch import Tensor
from torch.nn import functional

from amanuensis.audio.note_filters import audible_notes
from amanuensis.audio.wav import read_wav
from amanuensis.device import Device
from amanuensis.domain.instrument import Instrument
from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch

Network = Callable[[Tensor], dict[str, Tensor]]
Roll = dict[str, np.ndarray]

REPOSITORY = "xavriley/midi-transcription-models"
REVISION = "b7bec65a2b860aca72856b0feef58b5df407b777"
RATE = 16000
FRAMES_PER_SECOND = 100
FRAME = RATE // FRAMES_PER_SECOND
SEGMENT = 10 * RATE
BATCH = 8
KEYS = 88
LOWEST_KEY = 21
LEVEL = 0.1
SHORTEST_NOTE = 0.01
LOUDEST = 128
REBUILD_ARRAY: Any = np.zeros(0).__reduce__()[0]
PICKLED_ARRAYS: list[Callable[..., Any] | tuple[Callable[..., Any], str]] = [
    np.ndarray,
    np.dtype,
    type(np.dtype("int64")),
    type(np.dtype("float64")),
    (REBUILD_ARRAY, "numpy.core.multiarray._reconstruct"),
]


@dataclass(frozen=True)
class Specialist:
    weights: str
    threshold: float


SPECIALISTS = {
    Instrument.BASS: Specialist("filobass_20000_iterations.pth", 0.2),
    Instrument.GUITAR: Specialist("guitar-fl.pth", 0.4),
}


class SpecialistTranscriber:
    def __init__(self, device: Device) -> None:
        self._device = Device.CPU if device is Device.MPS else device
        self._lock = Lock()
        self._networks: dict[Instrument, Network] = {}

    def transcribe(self, audio: Path, instrument: Instrument) -> list[Note]:
        specialist = SPECIALISTS[instrument]
        rate, signal = read_wav(audio)
        with self._lock:
            if instrument not in self._networks:
                self._networks[instrument] = load_network(specialist.weights, self._device)
            roll = listen(self._networks[instrument], prepare(signal, rate))
        return audible_notes(read_notes(roll, specialist.threshold), signal, rate)


def load_network(weights: str, device: Device) -> Network:
    path = hf_hub_download(REPOSITORY, weights, revision=REVISION)
    network = Regress_onset_offset_frame_velocity_CRNN(FRAMES_PER_SECOND, KEYS)
    with torch.serialization.safe_globals(PICKLED_ARRAYS):
        network.load_state_dict(torch.load(path, map_location="cpu", weights_only=True)["model"])
    network.eval().to(str(device))
    return lambda segments: network(segments.to(str(device)))


def prepare(signal: np.ndarray, rate: int) -> Tensor:
    shared = gcd(RATE, rate)
    mono = resample_poly(signal.mean(axis=1), RATE // shared, rate // shared)
    loudness = np.sqrt(np.mean(mono**2))
    return torch.from_numpy(mono * LEVEL / (loudness + 1e-9)).float()


@torch.inference_mode()
def listen(network: Network, song: Tensor) -> Roll:
    whole = functional.pad(song, (0, -len(song) % SEGMENT))
    segments = whole.unfold(0, SEGMENT, SEGMENT // 2)
    heard = [network(batch) for batch in torch.split(segments, BATCH)]
    return {name: _join(torch.cat([part[name].cpu() for part in heard])) for name in heard[0]}


def _join(segments: Tensor) -> np.ndarray:
    length = SEGMENT // FRAME
    quarter = length // 4
    parts = [segment[quarter : length - quarter] for segment in segments]
    joined: np.ndarray = torch.cat(
        [segments[0, :quarter], *parts, segments[-1, length - quarter : length]]
    ).numpy()
    return joined


def read_notes(roll: Roll, threshold: float) -> list[Note]:
    reader = RegressionPostProcessor(
        FRAMES_PER_SECOND,
        classes_num=KEYS,
        onset_threshold=threshold,
        offset_threshold=0.3,
        frame_threshold=0.1,
        pedal_offset_threshold=0.2,
    )
    events, _ = reader.output_dict_to_midi_events(dict(roll))
    return sorted(_note(event) for event in events)


def _note(event: dict[str, float]) -> Note:
    start = float(event["onset_time"])
    end = max(float(event["offset_time"]), start + SHORTEST_NOTE)
    return Note(start, end, Pitch(int(event["midi_note"])), event["velocity"] / LOUDEST)
