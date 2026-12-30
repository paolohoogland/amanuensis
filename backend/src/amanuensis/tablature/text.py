from amanuensis.domain.tuning import Tuning
from amanuensis.tablature.fingering import Tab, TabNote


def to_text(tab: Tab, tuning: Tuning, columns: int = 24) -> str:
    rows = [tab.chords[start : start + columns] for start in range(0, len(tab.chords), columns)]
    blocks = [_row(row, tuning) for row in rows]
    if tab.unplayable:
        missing = ", ".join(f"{note.pitch} at {_clock(note.start)}" for note in tab.unplayable)
        blocks.append(f"Not playable in this tuning: {missing}\n")
    return "\n".join(blocks)


def _row(chords: list[list[TabNote]], tuning: Tuning) -> str:
    cells = [
        {played.position.string: str(played.position.fret) for played in chord} for chord in chords
    ]
    widths = [max(len(fret) for fret in cell.values()) for cell in cells]
    lines = [_clock(chords[0][0].note.start)]
    for string, pitch in enumerate(tuning.strings, start=1):
        frets = [
            cell.get(string, "").ljust(width, "-")
            for cell, width in zip(cells, widths, strict=True)
        ]
        lines.append(f"{pitch.name[:-1]}|-{'-'.join(frets)}-|")
    return "\n".join(lines) + "\n"


def _clock(seconds: float) -> str:
    minutes, rest = divmod(int(seconds), 60)
    return f"{minutes}:{rest:02d}"
