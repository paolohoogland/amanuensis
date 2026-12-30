from collections.abc import Sequence
from itertools import accumulate, groupby

import numpy as np

from amanuensis.guitars.places import ECHO, HOP, _attacks, pitch_bands, sections
from amanuensis.guitars.sections import SECTION, faded
from amanuensis.guitars.third_sound import Three, listen, median_places
from amanuensis.guitars.unmix import Parts, unmix_guitars

AGREEMENT = 0.5
ALIKE = 0.22

Playing = tuple[bool, ...]


def find_three(signal: np.ndarray, rate: int, section: float = SECTION) -> Three | None:
    if signal.shape[1] != 2:
        return None
    heard = [each for part in sections(signal, rate, section) if (each := listen(part, rate))]
    clear = [each.places for each in heard if each.clear]
    return median_places(clear) if clear and len(clear) >= AGREEMENT * len(heard) else None


def unmix_three(
    signal: np.ndarray, rate: int, places: Sequence[float], section: float = SECTION
) -> Parts:
    everyone = unmix_guitars(signal, rate, places)
    lengths = [len(part) for part in sections(signal, rate, section)]
    runs = [
        (who, sum(length for _, length in run))
        for who, run in groupby(
            zip(who_plays(everyone, rate, lengths), lengths, strict=True), key=lambda pair: pair[0]
        )
    ]
    ends = accumulate(length for _, length in runs)
    guitars = [np.zeros(signal.shape, dtype=np.float32) for _ in places]
    for (who, length), end in zip(runs, ends, strict=True):
        begin, stop, weight = faded(end - length, end, len(signal), rate)
        if all(who):
            parts = [guitar[begin:stop] for guitar in everyone]
        else:
            parts = _split_between(who, signal[begin:stop], rate, places)
        for guitar, part in zip(guitars, parts, strict=True):
            guitar[begin:stop] += weight * part
    return guitars


def who_plays(guitars: Parts, rate: int, lengths: list[int]) -> list[Playing]:
    ends = list(accumulate(lengths))
    around = [
        slice(max(end - length - length // 2, 0), end + length // 2)
        for end, length in zip(ends, lengths, strict=True)
    ]
    return steady([_playing([guitar[part] for guitar in guitars], rate) for part in around])


def steady(playing: list[Playing]) -> list[Playing]:
    guitars = [list(guitar) for guitar in zip(*playing, strict=True)]
    for guitar in guitars:
        for index in range(1, len(guitar) - 1):
            guitar[index] |= guitar[index - 1] and guitar[index + 1]
    return list(zip(*guitars, strict=True))


def _playing(parts: Parts, rate: int) -> Playing:
    levels = [float(np.mean(part**2)) for part in parts]
    if not any(levels):
        return (True,) * len(parts)
    attacks = [_attacks(pitch_bands(part, rate)) if any(part.flat) else None for part in parts]

    def is_echo(index: int) -> bool:
        own = attacks[index]
        louder = [
            other
            for other, level in zip(attacks, levels, strict=True)
            if level > levels[index] and other is not None
        ]
        return own is None or any(_likeness(own, other, rate) >= ALIKE for other in louder)

    return tuple(not is_echo(index) for index in range(len(parts)))


def _likeness(one: np.ndarray, other: np.ndarray, rate: int) -> float:
    size = 2 * one.shape[1]
    together = (np.fft.rfft(one, size).conj() * np.fft.rfft(other, size)).sum(axis=0)
    likeness = np.fft.irfft(together, size) / np.sqrt((one**2).sum() * (other**2).sum())
    reach = int(ECHO * rate / HOP)
    return float(max(likeness[:reach].max(), likeness[-reach:].max()))


def _split_between(who: Playing, signal: np.ndarray, rate: int, places: Sequence[float]) -> Parts:
    here = [place for place, plays in zip(places, who, strict=True) if plays]
    parts = iter(unmix_guitars(signal, rate, here) if len(here) > 1 else [signal])
    return [next(parts) if plays else np.zeros_like(signal) for plays in who]
