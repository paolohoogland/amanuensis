from pathlib import Path
from subprocess import CalledProcessError

import sphn
import torch
from demucs.audio import AudioFile, convert_audio

STEREO = 2


class UnreadableSongError(RuntimeError):
    pass


def load_song(path: Path, rate: int) -> torch.Tensor:
    try:
        samples, found = sphn.read(str(path))
    except Exception:
        return _load_with_ffmpeg(path, rate)
    return convert_audio(torch.from_numpy(samples), int(found), rate, STEREO)


def _load_with_ffmpeg(path: Path, rate: int) -> torch.Tensor:
    try:
        song: torch.Tensor = AudioFile(path).read(streams=0, samplerate=rate, channels=STEREO)
    except FileNotFoundError as error:
        raise UnreadableSongError(f"{path.name} needs FFmpeg, which is not installed") from error
    except CalledProcessError as error:
        raise UnreadableSongError(f"{path.name} is not a song FFmpeg can read") from error
    return song
