from pathlib import Path

import numpy as np
import pytest
import torch

from amanuensis.adapters import specialist_transcriber as transcriber_module
from amanuensis.adapters.demucs_separator import detect_devices
from amanuensis.adapters.specialist_transcriber import (
    BATCH,
    FRAME,
    KEYS,
    LOWEST_KEY,
    SEGMENT,
    SpecialistTranscriber,
    listen,
    prepare,
    read_notes,
)
from amanuensis.device import Device, resolve_device
from amanuensis.domain.instrument import Instrument
from amanuensis.domain.note import Note
from amanuensis.domain.pitch import Pitch
from tests.wav import write_pluck

FRAMES = SEGMENT // FRAME + 1
A3 = Pitch.from_name("A3")


def roll_of(*notes: tuple[int, int, Pitch]) -> dict[str, torch.Tensor]:
    roll = {
        name: torch.zeros(FRAMES, KEYS)
        for name in ("reg_onset_output", "reg_offset_output", "frame_output", "velocity_output")
    }
    for first, last, pitch in notes:
        key = pitch.midi - LOWEST_KEY
        for name, middle in (("reg_onset_output", first), ("reg_offset_output", last)):
            roll[name][middle - 2 : middle + 3, key] = torch.tensor([0.1, 0.3, 0.5, 0.3, 0.1])
        roll["frame_output"][first:last, key] = 1.0
        roll["velocity_output"][first, key] = 0.5
    return roll


@pytest.mark.parametrize("seconds", [3, 10, 12, 15, 100])
def test_hears_every_moment_of_the_song_once_and_in_order(seconds: int) -> None:
    song = torch.arange(seconds * 16000, dtype=torch.float32)

    def network(segments: torch.Tensor) -> dict[str, torch.Tensor]:
        assert len(segments) <= BATCH
        return {"frame_output": torch.nn.functional.pad(segments, (0, FRAME))[:, ::FRAME, None]}

    heard = listen(network, song)["frame_output"][:, 0]

    assert np.array_equal(heard[: seconds * 100], song[::FRAME].numpy())


def test_brings_a_stem_to_the_level_the_models_know() -> None:
    time = np.arange(44100) / 44100
    quiet = 0.01 * np.sin(2 * np.pi * 220 * time)
    stereo = np.stack([quiet, quiet], axis=1)

    prepared = prepare(stereo, 44100)

    assert prepared.shape == (16000,)
    assert float(prepared.square().mean().sqrt()) == pytest.approx(0.1, rel=0.01)


def test_leaves_silence_silent() -> None:
    assert prepare(np.zeros((44100, 2)), 44100).abs().max() == 0


def test_reads_the_notes_from_what_the_network_heard() -> None:
    roll = {name: part.numpy() for name, part in roll_of((100, 250, A3)).items()}

    [note] = read_notes(roll, threshold=0.4)

    assert (note.pitch, note.amplitude) == (A3, 0.5)
    assert (note.start, note.end) == (pytest.approx(1.0, abs=0.02), pytest.approx(2.5, abs=0.02))
    assert read_notes(roll, threshold=0.6) == []


def transcriber_hearing(
    monkeypatch: pytest.MonkeyPatch, *notes: tuple[int, int, Pitch]
) -> tuple[SpecialistTranscriber, list[tuple[str, Device]]]:
    loaded = []

    def load_network(weights: str, device: Device) -> transcriber_module.Network:
        loaded.append((weights, device))
        roll = {name: part[None] for name, part in roll_of(*notes).items()}
        return lambda segments: roll

    monkeypatch.setattr(transcriber_module, "load_network", load_network)
    return SpecialistTranscriber(Device.CPU), loaded


def pitches(notes: list[Note]) -> list[Pitch]:
    return [note.pitch for note in notes]


def test_every_instrument_has_its_own_model_loaded_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    transcriber, loaded = transcriber_hearing(monkeypatch, (100, 150, A3))
    write_pluck(tmp_path / "stem.wav")

    for instrument in (Instrument.BASS, Instrument.GUITAR, Instrument.GUITAR):
        assert pitches(transcriber.transcribe(tmp_path / "stem.wav", instrument)) == [A3]

    assert loaded == [
        ("filobass_20000_iterations.pth", Device.CPU),
        ("guitar-fl.pth", Device.CPU),
    ]


def test_ignores_notes_made_up_in_silence(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    before, played, after = (10, 40, A3), (100, 150, Pitch(60)), (400, 450, A3)
    transcriber, _ = transcriber_hearing(monkeypatch, before, played, after)
    write_pluck(tmp_path / "stem.wav", seconds=2.0, lead_in=0.5)

    assert pitches(transcriber.transcribe(tmp_path / "stem.wav", Instrument.GUITAR)) == [Pitch(60)]


@pytest.mark.slow
def test_runs_the_real_model(tmp_path: Path) -> None:
    write_pluck(tmp_path / "pluck.wav", hertz=220.0, lead_in=0.5)
    device = resolve_device(detect_devices())

    notes = SpecialistTranscriber(device).transcribe(tmp_path / "pluck.wav", Instrument.GUITAR)

    assert pitches(notes) == [A3]
    assert notes[0].start == pytest.approx(0.5, abs=0.03)
