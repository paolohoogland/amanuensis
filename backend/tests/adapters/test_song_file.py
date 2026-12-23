import subprocess
from pathlib import Path

import numpy as np
import pytest
import torch
from scipy.io import wavfile

from amanuensis.adapters import song_file
from amanuensis.adapters.song_file import UnreadableSongError, load_song


def test_loads_a_song_at_the_asked_rate_in_stereo(tmp_path: Path) -> None:
    time = np.arange(48000) / 48000
    mono = (0.5 * np.sin(2 * np.pi * 220 * time) * 32767).astype(np.int16)
    wavfile.write(tmp_path / "song.wav", 48000, mono)

    song = load_song(tmp_path / "song.wav", 44100)

    assert song.shape == (2, 44100)
    assert torch.equal(song[0], song[1])
    expected = 0.5 * np.sin(2 * np.pi * 220 * np.arange(44100) / 44100)
    assert np.allclose(song[0][1000:-1000], expected[1000:-1000], atol=0.01)


def test_asks_ffmpeg_for_formats_it_cannot_read(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "song.m4a").write_bytes(b"not really a song")
    read = torch.zeros(2, 100)

    class FakeFFmpeg:
        def __init__(self, path: Path) -> None:
            self.path = path

        def read(self, **settings: object) -> torch.Tensor:
            assert settings == {"streams": 0, "samplerate": 44100, "channels": 2}
            return read

    monkeypatch.setattr(song_file, "AudioFile", FakeFFmpeg)

    assert load_song(tmp_path / "song.m4a", 44100) is read


@pytest.mark.parametrize(
    ("problem", "message"),
    [
        (FileNotFoundError(), "song.m4a needs FFmpeg, which is not installed"),
        (subprocess.CalledProcessError(1, "ffmpeg"), "song.m4a is not a song FFmpeg can read"),
    ],
)
def test_says_why_a_song_cannot_be_read(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, problem: Exception, message: str
) -> None:
    (tmp_path / "song.m4a").write_bytes(b"not really a song")

    def failing(path: Path) -> None:
        raise problem

    monkeypatch.setattr(song_file, "AudioFile", failing)

    with pytest.raises(UnreadableSongError, match=message):
        load_song(tmp_path / "song.m4a", 44100)
