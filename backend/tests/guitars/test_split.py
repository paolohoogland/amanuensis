from pathlib import Path

import numpy as np

from amanuensis.audio.wav import read_wav, write_wav
from amanuensis.guitars.panning import WINDOW
from amanuensis.guitars.split import GuitarSplitter, split_by_panning
from tests.strums import RATE, level, melody, placed, strums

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


def three_sounds() -> tuple[np.ndarray, np.ndarray]:
    sides = [placed(melody(seed), -0.9) + placed(melody(seed + 50), 0.9) for seed in range(12)]
    silence = np.zeros_like(sides[0])
    middle = [placed(melody(seed + 80), 0.0) if seed >= 6 else silence for seed in range(12)]
    return np.concatenate(sides), np.concatenate(middle)


def test_a_third_guitar_gets_its_own_stem(tmp_path: Path) -> None:
    sides, middle = three_sounds()
    bass = np.concatenate([placed(melody(seed), 0.0) for seed in range(12)])
    splitter = GuitarSplitter(StemWriter({"guitar": sides + middle, "bass": bass}))

    stems = splitter.separate(tmp_path / "song.wav", tmp_path)

    assert stems == ["guitar_1", "guitar_2", "guitar_3", "bass"]
    parts = [read_wav(tmp_path / f"{stem}.wav")[1] for stem in stems[:3]]
    assert level(np.sum(parts, axis=0) - sides - middle) < level(sides) - 50


def test_a_bass_among_the_guitars_goes_back_to_the_bass(tmp_path: Path) -> None:
    sides, middle = three_sounds()
    bass = np.concatenate([placed(melody(seed), 0.0) for seed in range(12)])
    bass[len(bass) // 2 : len(bass) * 8 // 10] = 0
    splitter = GuitarSplitter(StemWriter({"bass": bass, "guitar": sides + middle}))

    stems = splitter.separate(tmp_path / "song.wav", tmp_path)

    assert stems == ["bass", "guitar_1", "guitar_2"]
    parts = [read_wav(tmp_path / f"{stem}.wav")[1] for stem in stems]
    assert level(np.sum(parts, axis=0) - sides - middle - bass) < level(sides) - 50
    without = slice(len(bass) * 6 // 10, len(bass) * 7 // 10)
    assert level(parts[0][without]) > level(middle[without]) - 3


def test_keeps_a_single_guitar_stem(tmp_path: Path) -> None:
    splitter = GuitarSplitter(StemWriter({"drums": TWO_GUITARS, "guitar": ONE_GUITAR}))

    assert splitter.separate(tmp_path / "song.wav", tmp_path) == ["drums", "guitar"]


def test_passes_songs_without_guitar_through(tmp_path: Path) -> None:
    splitter = GuitarSplitter(StemWriter({"drums": ONE_GUITAR}))

    assert splitter.separate(tmp_path / "song.wav", tmp_path) == ["drums"]
