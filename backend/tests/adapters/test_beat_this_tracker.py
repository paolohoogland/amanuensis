from pathlib import Path

import numpy as np
import pytest

from amanuensis.adapters import beat_this_tracker as tracker_module
from amanuensis.adapters.beat_this_tracker import BeatThisTracker
from amanuensis.adapters.demucs_separator import detect_devices
from amanuensis.bar_grid import bar_grid
from amanuensis.device import Device, resolve_device
from amanuensis.domain.beats import Beats
from tests.wav import write_clicks, write_tone


class FakeModel:
    def __init__(self, device: str) -> None:
        self.device = device
        self.calls = 0

    def __call__(self, signal: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
        self.calls += 1
        return np.array([0.5, 1.0, 1.5]), np.array([0.5])


@pytest.fixture
def models(monkeypatch: pytest.MonkeyPatch) -> list[FakeModel]:
    made: list[FakeModel] = []

    def load(device: str) -> FakeModel:
        made.append(FakeModel(device))
        return made[-1]

    monkeypatch.setattr(tracker_module, "Audio2Beats", load)
    return made


def test_reports_beats_bar_starts_and_song_length(models: list[FakeModel], tmp_path: Path) -> None:
    write_tone(tmp_path / "song.wav", seconds=2.0)

    beats = BeatThisTracker(Device.CPU).track(tmp_path / "song.wav")

    assert beats == Beats((0.5, 1.0, 1.5), (0.5,), duration=2.0)


def test_loads_the_model_once_on_the_chosen_device(models: list[FakeModel], tmp_path: Path) -> None:
    write_tone(tmp_path / "song.wav")
    tracker = BeatThisTracker(Device.MPS)

    tracker.track(tmp_path / "song.wav")
    tracker.track(tmp_path / "song.wav")

    assert [(model.device, model.calls) for model in models] == [("mps", 2)]


@pytest.mark.slow
def test_runs_the_real_model(tmp_path: Path) -> None:
    write_clicks(tmp_path / "clicks.wav", bpm=120, beats_per_bar=4, seconds=16.0)

    beats = BeatThisTracker(resolve_device(detect_devices())).track(tmp_path / "clicks.wav")
    grid = bar_grid(beats)

    assert grid.tempo == pytest.approx(120, rel=0.02)
    assert grid.beats_per_bar == 4
