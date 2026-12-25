import pytest
import torch

from amanuensis.adapters.overlap import in_chunks

CHUNK = 100


def halves(audio: torch.Tensor) -> torch.Tensor:
    return torch.stack([0.25 * audio, 0.75 * audio])


@pytest.mark.parametrize("length", [1, 30, 100, 101, 150, 737])
def test_keeps_every_sample_of_the_song(length: int) -> None:
    song = torch.rand(2, length) - 0.5

    parts = in_chunks(halves, song, CHUNK)

    assert parts.shape == (2, 2, length)
    assert torch.allclose(parts[0], 0.25 * song, atol=1e-6)
    assert torch.allclose(parts[1], 0.75 * song, atol=1e-6)


def test_only_hands_over_whole_chunks() -> None:
    lengths = []

    def listen(audio: torch.Tensor) -> torch.Tensor:
        lengths.append(audio.shape[-1])
        return halves(audio)

    in_chunks(listen, torch.rand(2, 737), CHUNK)

    assert set(lengths) == {CHUNK}


def test_fades_between_chunks() -> None:
    levels = iter([0.0, 0.0, 1.0, 1.0, 1.0, 1.0])

    def louder_later(audio: torch.Tensor) -> torch.Tensor:
        return torch.full((1, *audio.shape), next(levels))

    joined = in_chunks(louder_later, torch.zeros(2, 200), CHUNK)[0, 0]

    assert joined.diff().abs().max() < 0.05
    assert joined[-1] == pytest.approx(1.0)
