import numpy as np
import pytest

from amanuensis.panning import pan_clusters, stereo_spectrum

RATE = 44100


def tone(frequency: float = 220.0, seconds: float = 1.0) -> np.ndarray:
    time = np.arange(int(RATE * seconds)) / RATE
    return (0.3 * np.sin(2 * np.pi * frequency * time)).astype(np.float32)


def loudest_pan(left: float, right: float) -> float:
    spectrum = stereo_spectrum(np.stack([tone() * left, tone() * right], axis=1), RATE)
    return float(spectrum.pan().flat[np.argmax(spectrum.energy())])


@pytest.mark.parametrize(
    ("left", "right", "expected"),
    [(1.0, 0.0, -1.0), (0.0, 1.0, 1.0), (1.0, 1.0, 0.0), (1.0, 0.5, -1 / 3)],
)
def test_measures_where_sound_sits_between_left_and_right(
    left: float, right: float, expected: float
) -> None:
    assert loudest_pan(left, right) == pytest.approx(expected, abs=1e-3)


def test_rebuilds_the_original_signal() -> None:
    signal = np.stack([tone(220), tone(330)], axis=1)
    spectrum = stereo_spectrum(signal, RATE)

    assert np.allclose(spectrum.rebuild(np.ones_like(spectrum.energy())), signal, atol=1e-4)


def test_exposes_frame_times_and_bin_frequencies() -> None:
    spectrum = stereo_spectrum(np.stack([tone(), tone()], axis=1), RATE)

    assert spectrum.frequencies.shape[0] == spectrum.energy().shape[0]
    assert spectrum.times.shape[0] == spectrum.energy().shape[1]
    assert spectrum.times[0] <= 0 < spectrum.times[-1]


def test_finds_the_centers_of_two_pan_groups() -> None:
    values = np.array([-0.6, -0.5, -0.4, 0.4, 0.5, 0.6])

    low, high = pan_clusters(values, np.ones_like(values))

    assert low == pytest.approx(-0.5)
    assert high == pytest.approx(0.5)


def test_weights_pull_a_cluster_center() -> None:
    values = np.array([-0.6, -0.4, 0.5])

    low, _ = pan_clusters(values, np.array([3.0, 1.0, 1.0]))

    assert low == pytest.approx(-0.55)


def test_a_single_pan_position_gives_one_cluster() -> None:
    low, high = pan_clusters(np.full(5, 0.2), np.ones(5))

    assert low == high
