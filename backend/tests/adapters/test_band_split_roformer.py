import pytest
import torch

from amanuensis.adapters.band_split_roformer import BANDS, FFT_SIZE, BandSplitRoformer


@pytest.fixture
def network() -> BandSplitRoformer:
    torch.manual_seed(0)
    return BandSplitRoformer(stems=3, width=16, depth=2, heads=2, head_width=8).eval()


def test_the_bands_cover_every_frequency_once() -> None:
    assert sum(BANDS) == FFT_SIZE // 2 + 1


@torch.inference_mode()
def test_gives_every_stem_the_shape_of_the_song(network: BandSplitRoformer) -> None:
    assert network(torch.rand(2, 22050) - 0.5).shape == (3, 2, 22050)


@torch.inference_mode()
def test_finds_nothing_in_silence(network: BandSplitRoformer) -> None:
    assert network(torch.zeros(2, 22050)).abs().max() == 0


@torch.inference_mode()
def test_half_precision_hears_the_same(network: BandSplitRoformer) -> None:
    song = torch.rand(2, 22050) - 0.5
    precise = network(song)

    assert torch.allclose(network.halve()(song), precise, atol=0.01)
