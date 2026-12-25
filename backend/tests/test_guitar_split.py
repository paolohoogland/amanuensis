from pathlib import Path

import numpy as np

from amanuensis.audio_io import read_wav, write_wav
from amanuensis.guitar_split import GuitarSplitter, split_by_panning
from amanuensis.panning import WINDOW
from tests.strums import RATE, level, placed, strums

FIRST, SECOND = placed(strums(1), -0.4), placed(strums(2), 0.5)
TWO_GUITARS = FIRST + SECOND
ONE_GUITAR = placed(strums(1), 0.0)
STEADY = slice(WINDOW, -WINDOW)


def test_splits_two_panned_guitars_into_left_and_right() -> None:
    split = split_by_panning(TWO_GUITARS, RATE)

    assert split is not None
    for part, guitar in zip(split, (FIRST, SECOND), strict=True):
        assert level((part - guitar)[STEADY]) < level(guitar) - 6


def test_keeps_the_whole_sound_of_both_guitars() -> None:
    split = split_by_panning(TWO_GUITARS, RATE)

    assert split is not None
    assert level((split[0] + split[1] - TWO_GUITARS)[STEADY]) < level(TWO_GUITARS) - 60


def test_a_guitar_playing_alone_does_not_leak_into_the_other() -> None:
    alone = placed(strums(3), -0.4)

    split = split_by_panning(np.concatenate([alone, TWO_GUITARS]), RATE)

    assert split is not None
    first, second = (part[: len(alone) - WINDOW] for part in split)
    assert level(second) < level(first) - 30


def test_does_not_split_one_guitar() -> None:
    assert split_by_panning(ONE_GUITAR, RATE) is None


class StemWriter:
    def __init__(self, stems: dict[str, np.ndarray]) -> None:
        self.stems = stems

    def separate(self, source: Path, target: Path) -> list[str]:
        for name, signal in self.stems.items():
            write_wav(target / f"{name}.wav", RATE, signal)
        return list(self.stems)


def test_replaces_a_two_guitar_stem_with_one_stem_per_guitar(tmp_path: Path) -> None:
    splitter = GuitarSplitter(StemWriter({"drums": ONE_GUITAR, "guitar": TWO_GUITARS}))

    stems = splitter.separate(tmp_path / "song.wav", tmp_path)

    assert stems == ["drums", "guitar_1", "guitar_2"]
    first = read_wav(tmp_path / "guitar_1.wav")[1]
    assert level((first - FIRST)[STEADY]) < level(FIRST) - 6


def test_keeps_a_single_guitar_stem(tmp_path: Path) -> None:
    splitter = GuitarSplitter(StemWriter({"drums": TWO_GUITARS, "guitar": ONE_GUITAR}))

    assert splitter.separate(tmp_path / "song.wav", tmp_path) == ["drums", "guitar"]


def test_passes_songs_without_guitar_through(tmp_path: Path) -> None:
    splitter = GuitarSplitter(StemWriter({"drums": ONE_GUITAR}))

    assert splitter.separate(tmp_path / "song.wav", tmp_path) == ["drums"]
