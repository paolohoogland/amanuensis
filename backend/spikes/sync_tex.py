import argparse
from itertools import accumulate, pairwise
from pathlib import Path

from write_tab import tex

from amanuensis.adapters.beat_this_tracker import BeatThisTracker
from amanuensis.adapters.torch_devices import detect_devices
from amanuensis.bars.grid import BarGrid, bar_grid
from amanuensis.device import resolve_device
from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch
from amanuensis.domain.tuning import STANDARD
from amanuensis.tablature.score import write_score

BAR_START, BEAT = Pitch.from_name("E2"), Pitch.from_name("E3")


def counted(grid: BarGrid) -> list[Note]:
    lines = set(accumulate(grid.bar_lengths, initial=0))
    return [
        Note(start, end, BAR_START if index in lines else BEAT, 1.0)
        for index, (start, end) in enumerate(pairwise(grid.beats))
        if start >= 0
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("song", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()

    grid = bar_grid(BeatThisTracker(resolve_device(detect_devices())).track(args.song))
    args.target.write_text(tex(args.song.stem, write_score(counted(grid), grid, STANDARD)))
    print(f"{len(grid.bar_lengths)} bars")


if __name__ == "__main__":
    main()
