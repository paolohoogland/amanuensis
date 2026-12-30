from pathlib import Path

import numpy as np

from amanuensis.audio.wav import read_wav, write_wav
from amanuensis.domain.stems import BASS, GUITAR, guitar_names
from amanuensis.guitars.missing_bass import missing_bass
from amanuensis.guitars.places import find_guitars
from amanuensis.guitars.sections import unmix_sections
from amanuensis.guitars.unmix import Parts
from amanuensis.ports import Separator


def split_by_panning(signal: np.ndarray, rate: int) -> Parts | None:
    places = find_guitars(signal, rate)
    return None if places is None else unmix_sections(signal, rate, places)


class GuitarSplitter:
    def __init__(self, inner: Separator) -> None:
        self._inner = inner

    def separate(self, source: Path, target: Path) -> list[str]:
        stems = self._inner.separate(source, target)
        if GUITAR not in stems:
            return stems
        rate, signal = read_wav(target / f"{GUITAR}.wav")
        split = split_by_panning(signal, rate)
        if split is None:
            return stems
        if len(split) > 2 and BASS in stems:
            split = _return_bass(split, target / f"{BASS}.wav")
        names = guitar_names(len(split))
        for name, part in zip(names, split, strict=True):
            write_wav(target / f"{name}.wav", rate, part)
        index = stems.index(GUITAR)
        return [*stems[:index], *names, *stems[index + 1 :]]


def _return_bass(guitars: Parts, bass_file: Path) -> Parts:
    rate, bass = read_wav(bass_file)
    *others, third = guitars
    found = missing_bass(third, bass, np.sum(guitars, axis=0), rate)
    if not found.any():
        return guitars
    write_wav(bass_file, rate, bass + found)
    rest = third - found
    return [*others, rest] if rest.any() else others
