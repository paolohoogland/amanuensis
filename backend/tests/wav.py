import wave
from pathlib import Path

import numpy as np

SAMPLE_RATE = 44100


def write_tone(path: Path, amplitude: float = 0.3, seconds: float = 2.0) -> None:
    time = np.arange(int(SAMPLE_RATE * seconds)) / SAMPLE_RATE
    tone = (amplitude * np.sin(2 * np.pi * 110 * time) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as file:
        file.setnchannels(2)
        file.setsampwidth(2)
        file.setframerate(SAMPLE_RATE)
        file.writeframes(np.repeat(tone, 2).tobytes())


def write_pluck(
    path: Path, hertz: float = 110.0, seconds: float = 2.0, lead_in: float = 0.5
) -> None:
    time = np.arange(int(SAMPLE_RATE * seconds)) / SAMPLE_RATE
    harmonics = sum(np.sin(2 * np.pi * hertz * k * time) / k for k in range(1, 7))
    pluck = harmonics * np.exp(-2 * time)
    silence = np.zeros(int(SAMPLE_RATE * lead_in))
    signal = np.concatenate([silence, 0.4 * pluck / np.abs(pluck).max()])
    with wave.open(str(path), "wb") as file:
        file.setnchannels(2)
        file.setsampwidth(2)
        file.setframerate(SAMPLE_RATE)
        file.writeframes(np.repeat((signal * 32767).astype(np.int16), 2).tobytes())
