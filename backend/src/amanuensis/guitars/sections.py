from itertools import accumulate, groupby

import numpy as np

from amanuensis.guitars.likeness import attacks_are_alike, both_cover_all_pitches, pitch_bands
from amanuensis.guitars.panning import stereo_spectrum
from amanuensis.guitars.places import Places, likeliest_places
from amanuensis.guitars.third_sound import Third, listen, third_sounds
from amanuensis.guitars.timeline import SECTION, is_silent, sections
from amanuensis.guitars.unmix import Parts, unmix_guitars

MOVED = 0.15
FADE = 0.5
MARGIN = 1.5

Choice = Places | Third | int


def unmix_sections(signal: np.ndarray, rate: int, song: Places, section: float = SECTION) -> Parts:
    parts = sections(signal, rate, section)
    thirds = third_sounds([listen(part, rate) for part in parts])
    choices = [
        (third or choose(part, rate, song), len(part))
        for third, part in zip(thirds, parts, strict=True)
    ]
    runs = [
        (choice, sum(length for _, length in run))
        for choice, run in groupby(choices, key=lambda pair: pair[0])
    ]
    ends = list(accumulate(length for _, length in runs))
    guitars = list(np.zeros((3, *signal.shape), dtype=np.float32))
    for (choice, length), end in zip(runs, ends, strict=True):
        begin, stop, weight = faded(end - length, end, len(signal), rate)
        parts = _split(signal[begin:stop], rate, choice, song)
        for guitar, part in zip(guitars, parts, strict=False):
            guitar[begin:stop] += weight * part
    return guitars if guitars[2].any() else guitars[:2]


def choose(section: np.ndarray, rate: int, song: Places) -> Choice:
    if is_silent(section):
        return song
    spectrum = stereo_spectrum(section, rate)
    low, high = likeliest_places(spectrum)
    middle = sum(song) / 2
    if low < middle < high:
        moved = max(abs(low - song[0]), abs(high - song[1])) > MOVED
        first, second = (pitch_bands(part, rate) for part in spectrum.unmix(low, high))
        return (low, high) if moved and both_cover_all_pitches(first, second) else song
    first, second = (pitch_bands(part, rate) for part in spectrum.unmix(*song))
    return int(low >= middle) if attacks_are_alike(first, second, rate) else song


def _split(signal: np.ndarray, rate: int, choice: Choice, song: Places) -> Parts:
    if isinstance(choice, int):
        silence = np.zeros_like(signal)
        return [silence, signal] if choice else [signal, silence]
    if isinstance(choice, tuple):
        return unmix_guitars(signal, rate, choice)
    left, middle, right = unmix_guitars(signal, rate, choice.places)
    if not choice.same_sides:
        return [left, right, middle]
    sides = left + right
    return [sides, middle] if choice.places[1] > sum(song) / 2 else [middle, sides]


def faded(start: int, end: int, length: int, rate: int) -> tuple[int, int, np.ndarray]:
    margin, fade = int(MARGIN * rate), int(FADE * rate)
    begin, stop = max(start - margin, 0), min(end + margin, length)
    times = np.arange(begin, stop)
    rising = np.clip((times - start) / fade + 0.5, 0, 1) if start else np.ones(len(times))
    falling = np.clip((end - times) / fade + 0.5, 0, 1) if end < length else np.ones(len(times))
    return begin, stop, np.minimum(rising, falling).astype(np.float32)[:, None]
