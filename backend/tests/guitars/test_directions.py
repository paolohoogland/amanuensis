import numpy as np
import pytest

from amanuensis.guitars.directions import ANGLES, angle_at, loudest_tiles, pan_at
from amanuensis.guitars.panning import stereo_spectrum
from tests.strums import RATE, placed, strums


@pytest.mark.parametrize(("angle", "pan"), [(0.0, -1.0), (np.pi / 4, 0.0), (np.pi / 2, 1.0)])
def test_every_angle_is_a_pan(angle: float, pan: float) -> None:
    assert pan_at(angle) == pytest.approx(pan)
    assert angle_at(pan) == pytest.approx(angle)


@pytest.mark.parametrize("pan", [-0.6, 0.0, 0.8])
def test_a_guitar_fits_best_where_it_sits(pan: float) -> None:
    tiles = loudest_tiles(stereo_spectrum(placed(strums(1), pan), RATE))

    best = min(ANGLES, key=lambda angle: tiles.misfits(angle).mean())

    assert pan_at(best) == pytest.approx(pan, abs=0.06)


def test_a_sample_keeps_both_sides_together() -> None:
    tiles = loudest_tiles(stereo_spectrum(placed(strums(1), 0.5), RATE)).sample(100)

    assert len(tiles.left) == len(tiles.right) == 100
    assert np.abs(tiles.right) == pytest.approx(3 * np.abs(tiles.left), rel=1e-3)
