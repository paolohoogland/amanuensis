from pathlib import Path

from amanuensis.domain.beats import Beats
from amanuensis.domain.instrument import Instrument
from amanuensis.domain.note import Note
from tests.wav import write_tone


class FakeSeparator:
    def __init__(self, amplitudes: dict[str, float] | None = None) -> None:
        self.amplitudes = amplitudes or {"drums": 0.3, "guitar": 0.3}
        self.received: list[bytes] = []

    def separate(self, source: Path, target: Path) -> list[str]:
        self.received.append(source.read_bytes())
        for name, amplitude in self.amplitudes.items():
            write_tone(target / f"{name}.wav", amplitude, seconds=0.1)
        return list(self.amplitudes)


class FailingSeparator:
    def separate(self, source: Path, target: Path) -> list[str]:
        raise RuntimeError("model exploded")


class FakeTranscriber:
    def __init__(self, notes: dict[Instrument, list[Note]] | None = None) -> None:
        self.notes = notes or {}
        self.calls: list[tuple[str, Instrument, bool]] = []

    def transcribe(self, audio: Path, instrument: Instrument, isolated: bool) -> list[Note]:
        self.calls.append((audio.stem, instrument, isolated))
        return self.notes[instrument]


class FailingTranscriber:
    def transcribe(self, audio: Path, instrument: Instrument, isolated: bool) -> list[Note]:
        raise RuntimeError("no notes today")


class FakeBeatTracker:
    def __init__(self, beats: Beats | None = None) -> None:
        self.beats = beats or Beats((0.0, 0.5), (0.0,), duration=2.0)
        self.calls: list[str] = []

    def track(self, audio: Path) -> Beats:
        self.calls.append(audio.stem)
        return self.beats


class FailingBeatTracker:
    def track(self, audio: Path) -> Beats:
        raise RuntimeError("no beats today")
