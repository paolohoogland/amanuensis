from collections.abc import Callable

import torch
from torch import Tensor
from torch.nn import functional


def in_chunks(separate: Callable[[Tensor], Tensor], song: Tensor, chunk: int) -> Tensor:
    step = chunk // 2
    margin = chunk - step
    length = song.shape[-1]
    padded = functional.pad(song, (margin, margin + -(length + margin) % step))
    fade = torch.hann_window(chunk + 2, periodic=False)[1:-1]
    weights = torch.zeros(padded.shape[-1])
    total: Tensor | None = None
    for start in range(0, padded.shape[-1] - chunk + 1, step):
        part = slice(start, start + chunk)
        found = separate(padded[:, part]).cpu()
        if total is None:
            total = torch.zeros((len(found), *padded.shape))
        total[..., part] += found * fade
        weights[part] += fade
    assert total is not None
    return (total / weights.clamp(min=1e-8))[..., margin : margin + length]
