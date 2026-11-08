import numpy as np

from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch
from amanuensis.panning import pan_clusters, stereo_spectrum

HARMONICS = 4
HALF_SEMITONE = 0.5


def assign_by_pan(
    notes: list[Note], signal: np.ndarray, rate: int
) -> tuple[list[Note], list[Note]]:
    if not notes:
        return [], []
    spectrum = stereo_spectrum(signal, rate)
    pan, energy = spectrum.pan(), spectrum.energy()
    positions, weights = [], []
    for note in notes:
        region = np.ix_(
            _harmonic_bins(spectrum.frequencies, note.pitch), _frames(spectrum.times, note)
        )
        positions.append(float(np.average(pan[region], weights=energy[region] + 1e-12)))
        weights.append(float(energy[region].sum()))
    low, high = pan_clusters(np.array(positions), np.array(weights))
    if low == high:
        return list(notes), []
    threshold = (low + high) / 2
    first = [note for note, position in zip(notes, positions, strict=True) if position < threshold]
    second = [
        note for note, position in zip(notes, positions, strict=True) if position >= threshold
    ]
    return first, second


def _harmonic_bins(frequencies: np.ndarray, pitch: Pitch) -> np.ndarray:
    safe = np.maximum(frequencies, 1e-9)
    distances = [
        np.abs(12 * np.log2(safe / (harmonic * pitch.frequency)))
        for harmonic in range(1, HARMONICS + 1)
    ]
    return np.asarray(np.min(distances, axis=0) < HALF_SEMITONE)


def _frames(times: np.ndarray, note: Note) -> np.ndarray:
    frames = (times >= note.start) & (times <= note.end)
    if not frames.any():
        frames[np.argmin(np.abs(times - note.start))] = True
    return np.asarray(frames)
