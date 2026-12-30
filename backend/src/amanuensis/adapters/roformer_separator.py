from collections.abc import Callable
from functools import cached_property
from pathlib import Path
from threading import Lock

import torch
from huggingface_hub import hf_hub_download
from torch import Tensor

from amanuensis.adapters.band_split_roformer import BandSplitRoformer
from amanuensis.adapters.overlap import in_chunks
from amanuensis.adapters.song_file import load_song
from amanuensis.audio.wav import write_wav
from amanuensis.device import Device

REPOSITORY = "FractalSurfer/BS-RoFormer-SW-6stem"
REVISION = "2b98254b19bdab07ce225d884ec4aa9dd8aafce1"
WEIGHTS = "BS-Rofo-SW-Fixed.ckpt"
STEMS = ("bass", "drums", "other", "vocals", "guitar", "piano")
OTHER = STEMS.index("other")
RATE = 44100
CHUNK = 588800


def load_network(device: Device) -> Callable[[Tensor], Tensor]:
    weights = hf_hub_download(REPOSITORY, WEIGHTS, revision=REVISION)
    network = BandSplitRoformer(stems=len(STEMS))
    network.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True))
    if device is not Device.CPU:
        network.halve()
    network.eval().to(str(device))
    return lambda song: network(song.to(str(device)))


class RoformerSeparator:
    def __init__(self, device: Device) -> None:
        self._device = device
        self._lock = Lock()

    @cached_property
    def _network(self) -> Callable[[Tensor], Tensor]:
        return load_network(self._device)

    @torch.inference_mode()
    def separate(self, source: Path, target: Path) -> list[str]:
        song = load_song(source, RATE)
        with self._lock:
            stems = in_chunks(self._network, song, CHUNK)
        stems[OTHER] += song - stems.sum(dim=0)
        stems /= stems.abs().max().clamp(min=1)
        for name, stem in zip(STEMS, stems, strict=True):
            write_wav(target / f"{name}.wav", RATE, stem.numpy().T)
        return list(STEMS)
