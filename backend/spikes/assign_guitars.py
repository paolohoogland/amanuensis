import argparse
from pathlib import Path

import numpy as np
import pretty_midi
from scipy.signal import ShortTimeFFT
from scipy.signal.windows import hann

from amanuensis.audio.wav import read_wav, write_wav
from amanuensis.guitars.panning import HOP, WINDOW

HARMONICS = 4
UNCERTAIN = 0.1


def pan_clusters(values: np.ndarray, weights: np.ndarray) -> tuple[float, float]:
    low, high = (float(value) for value in np.quantile(values, [0.25, 0.75]))
    for _ in range(50):
        below = values < (low + high) / 2
        if below.all() or not below.any():
            return low, low
        low = float(np.average(values[below], weights=weights[below]))
        high = float(np.average(values[~below], weights=weights[~below]))
    return low, high


def note_bins(frequencies: np.ndarray, pitch: int) -> np.ndarray:
    fundamental = 440.0 * 2 ** ((pitch - 69) / 12)
    safe = np.maximum(frequencies, 1e-9)
    distances = [np.abs(12 * np.log2(safe / (k * fundamental))) for k in range(1, HARMONICS + 1)]
    return np.min(distances, axis=0) < 0.5


def note_frames(times: np.ndarray, note: pretty_midi.Note) -> np.ndarray:
    frames = (times >= note.start) & (times <= note.end)
    if not frames.any():
        frames[np.argmin(np.abs(times - note.start))] = True
    return frames


def overlay(audio: np.ndarray, notes: list[pretty_midi.Note], rate: int) -> np.ndarray:
    midi = pretty_midi.PrettyMIDI()
    instrument = pretty_midi.Instrument(program=25)
    instrument.notes = notes
    midi.instruments.append(instrument)
    synth = midi.synthesize(fs=rate)[: len(audio)]
    synth = np.pad(synth, (0, len(audio) - len(synth)))
    synth = 0.3 * synth / max(np.abs(synth).max(), 1e-9)
    return np.stack([audio.mean(axis=1) * 0.7, synth], axis=1)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("stems_dir", type=Path)
    args = parser.parse_args()

    rate, guitar = read_wav(args.stems_dir / "guitar.wav")
    midi = pretty_midi.PrettyMIDI(str(args.stems_dir / "guitar_basic_pitch.mid"))
    notes = midi.instruments[0].notes

    stft = ShortTimeFFT(hann(WINDOW, sym=False), hop=HOP, fs=rate)
    left, right = np.abs(stft.stft(guitar[:, 0])), np.abs(stft.stft(guitar[:, 1]))
    times, frequencies = stft.t(len(guitar)), stft.f

    pans, energies = [], []
    for note in notes:
        region = np.ix_(note_bins(frequencies, note.pitch), note_frames(times, note))
        note_left, note_right = left[region].sum(), right[region].sum()
        pans.append((note_right - note_left) / (note_right + note_left + 1e-9))
        energies.append(float((left[region] ** 2 + right[region] ** 2).sum()))
    pan, energy = np.array(pans), np.array(energies)

    low, high = pan_clusters(pan, energy)
    threshold = (low + high) / 2
    first = [note for note, value in zip(notes, pan, strict=True) if value < threshold]
    second = [note for note, value in zip(notes, pan, strict=True) if value >= threshold]
    uncertain = int(np.sum(np.abs(pan - threshold) < UNCERTAIN))

    print(f"note pan clusters: {low:+.2f} / {high:+.2f}  threshold {threshold:+.2f}")
    print(f"guitar 1: {len(first)} notes  guitar 2: {len(second)} notes  of {len(notes)}")
    share = uncertain / len(notes)
    print(f"uncertain (within {UNCERTAIN} of threshold): {uncertain} ({share:.0%})")

    target = args.stems_dir / "guitar_split"
    for index, assigned in ((1, first), (2, second)):
        _, audio = read_wav(target / f"pan_{index}.wav")
        write_wav(target / f"assigned_{index}_overlay.wav", rate, overlay(audio, assigned, rate))
    print(f"-> {target}/assigned_[1|2]_overlay.wav (left: guitar audio, right: notes)")


if __name__ == "__main__":
    main()
