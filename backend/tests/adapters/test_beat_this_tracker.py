from pathlib import Path

import numpy as np
import pytest
import torch

from amanuensis.adapters import beat_this_tracker as tracker_module
from amanuensis.adapters.beat_this_tracker import BeatThisTracker
from amanuensis.adapters.demucs_separator import detect_devices
from amanuensis.bar_grid import bar_grid
from amanuensis.device import Device, resolve_device
from tests.wav import write_clicks, write_tone


class FakeModel:
    def __init__(self, device: str) -> None:
        self.device = device
        self.calls = 0

    def signal2spect(self, signal: np.ndarray, rate: int) -> torch.Tensor:
        spectrogram = torch.zeros(100, 2)
        spectrogram[10:20] = torch.tensor([4.0, 2.0])
        return spectrogram

    def spect2frames(self, spectrogram: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        self.calls += 1
        return torch.arange(100.0), -torch.arange(100.0)


@pytest.fixture
def models(monkeypatch: pytest.MonkeyPatch) -> list[FakeModel]:
    made: list[FakeModel] = []

    def load(device: str) -> FakeModel:
        made.append(FakeModel(device))
        return made[-1]

    monkeypatch.setattr(tracker_module, "Audio2Frames", load)
    return made


def test_scores_every_moment_of_the_song(models: list[FakeModel], tmp_path: Path) -> None:
    write_tone(tmp_path / "song.wav", seconds=2.0)

    scores = BeatThisTracker(Device.CPU).track(tmp_path / "song.wav")

    assert (scores.beat[3], scores.bar_start[3]) == (3.0, -3.0)
    assert scores.duration == pytest.approx(2.0)


def test_hears_where_sounds_begin_but_not_where_they_end(
    models: list[FakeModel], tmp_path: Path
) -> None:
    write_tone(tmp_path / "song.wav", seconds=2.0)

    onset = BeatThisTracker(Device.CPU).track(tmp_path / "song.wav").onset

    assert onset[10] == pytest.approx(3.0)
    assert onset.sum() == pytest.approx(3.0)


def test_loads_the_model_once_on_the_chosen_device(models: list[FakeModel], tmp_path: Path) -> None:
    write_tone(tmp_path / "song.wav")
    tracker = BeatThisTracker(Device.MPS)

    tracker.track(tmp_path / "song.wav")
    tracker.track(tmp_path / "song.wav")

    assert [(model.device, model.calls) for model in models] == [("mps", 2)]


@pytest.mark.slow
def test_runs_the_real_model(tmp_path: Path) -> None:
    write_clicks(tmp_path / "clicks.wav", bpm=120, beats_per_bar=4, seconds=16.0)

    scores = BeatThisTracker(resolve_device(detect_devices())).track(tmp_path / "clicks.wav")
    grid = bar_grid(scores)

    assert scores.duration == pytest.approx(16.0, abs=0.05)
    assert set(grid.bar_lengths) == {4}
    assert np.median(grid.tempos) == pytest.approx(120, rel=0.02)
