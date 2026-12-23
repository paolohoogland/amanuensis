from pathlib import Path

import numpy as np
import pytest
import torch

from amanuensis.adapters import roformer_separator as separator_module
from amanuensis.adapters.demucs_separator import detect_devices
from amanuensis.adapters.roformer_separator import STEMS, RoformerSeparator
from amanuensis.audio_io import read_wav
from amanuensis.device import Device, resolve_device
from tests.wav import write_tone

SHARES = {"bass": 0.5, "guitar": 0.3}


def separated(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, shares: dict[str, float]
) -> dict[str, np.ndarray]:
    def network(audio: torch.Tensor) -> torch.Tensor:
        return torch.stack([shares.get(name, 0.0) * audio for name in STEMS])

    monkeypatch.setattr(separator_module, "load_network", lambda device: network)
    monkeypatch.setattr(separator_module, "CHUNK", 4096)
    write_tone(tmp_path / "song.wav", amplitude=0.8, seconds=0.5)
    names = RoformerSeparator(Device.CPU).separate(tmp_path / "song.wav", tmp_path)
    return {name: read_wav(tmp_path / f"{name}.wav")[1] for name in names}


def test_writes_one_file_per_stem(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    stems = separated(monkeypatch, tmp_path, SHARES)

    song = read_wav(tmp_path / "song.wav")[1]
    assert list(stems) == ["bass", "drums", "other", "vocals", "guitar", "piano"]
    assert np.allclose(stems["bass"], 0.5 * song, atol=1e-3)
    assert np.allclose(stems["guitar"], 0.3 * song, atol=1e-3)
    assert np.abs(stems["drums"]).max() < 1e-3


def test_the_stems_add_up_to_the_whole_song(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    stems = separated(monkeypatch, tmp_path, SHARES)

    song = read_wav(tmp_path / "song.wav")[1]
    assert np.allclose(stems["other"], 0.2 * song, atol=1e-3)
    assert np.allclose(sum(stems.values()), song, atol=1e-3)


def test_turns_all_stems_down_together_when_one_is_too_loud(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    stems = separated(monkeypatch, tmp_path, {"bass": 2.5, "guitar": 0.5})

    song = read_wav(tmp_path / "song.wav")[1]
    assert np.allclose(stems["bass"], song / 0.8, atol=1e-3)
    assert np.allclose(stems["guitar"], song / 4, atol=1e-3)


@pytest.mark.slow
def test_separates_a_song_into_six_wav_stems(tmp_path: Path) -> None:
    write_tone(tmp_path / "tone.wav")
    target = tmp_path / "stems"
    target.mkdir()

    stems = RoformerSeparator(resolve_device(detect_devices())).separate(
        tmp_path / "tone.wav", target
    )

    assert sorted(path.stem for path in target.glob("*.wav")) == sorted(stems)
    rate, song = read_wav(tmp_path / "tone.wav")
    assert read_wav(target / "bass.wav")[0] == rate
    assert np.allclose(sum(read_wav(target / f"{name}.wav")[1] for name in stems), song, atol=1e-3)
