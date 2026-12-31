from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import accumulate
from pathlib import Path

import numpy as np
import soundfile as sf
from bench_split_songs import RATE, Place, place
from scipy.signal import butter, resample_poly, sosfilt

from amanuensis.guitars.unmix import Parts, unmix_guitars

PIECE_SECONDS = 20
FADE = int(0.01 * RATE)
DRIVE = 3.0
CABINET = (90, 4500)
DARKEST = 1200

Places = tuple[Place, ...]


@dataclass(frozen=True)
class Moment:
    seconds: float
    guitars: tuple[Places, ...]


Song = tuple[Moment, ...]
Takes = Sequence[np.ndarray]


def edges(song: Song) -> list[tuple[int, int]]:
    ends = [int(end * RATE) for end in accumulate(moment.seconds for moment in song)]
    return list(zip([0, *ends], ends, strict=False))


def play(song: Song, guitars: Sequence[Takes], seed: int) -> list[np.ndarray]:
    random = np.random.default_rng(seed)
    played = [np.zeros((len(takes[0]), 2)) for takes in guitars]
    for moment, (start, end) in zip(song, edges(song), strict=True):
        for guitar, takes, places in zip(played, guitars, moment.guitars, strict=True):
            for take, where in zip(takes, places, strict=False):
                guitar[start:] += place(only(take, start, end)[start:], where, random)
    return played


def only(sound: np.ndarray, start: int, end: int) -> np.ndarray:
    times = np.arange(len(sound))
    return np.asarray(sound * np.clip(np.minimum(times - start, end - times) / FADE, 0, 1))


def split_at_the_right_places(stem: np.ndarray, song: Song) -> Parts:
    guitars = [np.zeros(stem.shape, dtype=np.float32) for _ in song[0].guitars]
    for moment, (start, end) in zip(song, edges(song), strict=True):
        part = stem[start:end].astype(np.float32)
        pans = [where.pan for places in moment.guitars for where in places]
        sounds = iter(unmix_guitars(part, RATE, pans) if len(pans) > 1 else [part])
        for guitar, places in zip(guitars, moment.guitars, strict=True):
            for _ in places:
                guitar[start:end] += next(sounds)
    return guitars


def recording(guitarset: Path, pieces: list[str], part: str, level: float) -> np.ndarray:
    sounds = []
    for piece in pieces:
        signal, rate = sf.read(guitarset / "audio" / f"{piece}_{part}_mic.wav")
        signal = resample_poly(signal, RATE, rate) if rate != RATE else signal
        sound = only(signal[: PIECE_SECONDS * RATE], 0, PIECE_SECONDS * RATE)
        sounds.append(level * sound / np.sqrt(np.mean(sound**2)))
    return np.concatenate(sounds)


def clean(sound: np.ndarray) -> np.ndarray:
    return sound


def driven(sound: np.ndarray) -> np.ndarray:
    pushed = np.tanh(DRIVE * sound / np.sqrt(np.mean(sound**2)))
    cabinet = butter(2, CABINET, "band", fs=RATE, output="sos")
    return _as_loud_as(sound, sosfilt(cabinet, pushed))


def dark(sound: np.ndarray) -> np.ndarray:
    return _as_loud_as(sound, sosfilt(butter(2, DARKEST, "low", fs=RATE, output="sos"), sound))


def _as_loud_as(sound: np.ndarray, changed: np.ndarray) -> np.ndarray:
    return np.asarray(changed * np.sqrt(np.mean(sound**2) / np.mean(changed**2)))


TONES: dict[str, Callable[[np.ndarray], np.ndarray]] = {
    "clean": clean,
    "driven": driven,
    "dark": dark,
}
