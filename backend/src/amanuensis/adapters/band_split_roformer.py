import math
from typing import Self

import torch
from torch import Tensor, nn
from torch.nn import functional

FFT_SIZE = 2048
HOP = 512
CHANNELS = 2
BANDS = (*(2,) * 24, *(4,) * 12, *(12,) * 8, *(24,) * 8, *(48,) * 8, 128, 129)
GROWTH = 4


class RMSNorm(nn.Module):
    def __init__(self, width: int) -> None:
        super().__init__()
        self.scale = math.sqrt(width)
        self.gamma = nn.Parameter(torch.ones(width))

    def forward(self, x: Tensor) -> Tensor:
        direction = functional.normalize(x.float(), dim=-1).to(self.gamma.dtype)
        return direction * self.scale * self.gamma


class Rotary(nn.Module):
    def __init__(self, width: int) -> None:
        super().__init__()
        self.freqs = nn.Parameter(1 / 10000 ** (torch.arange(0, width, 2) / width))

    def forward(self, x: Tensor) -> Tensor:
        angles = torch.arange(x.shape[-2], device=x.device)[:, None] * self.freqs
        cos, sin = angles.cos().to(x.dtype), angles.sin().to(x.dtype)
        even, odd = x[..., 0::2], x[..., 1::2]
        return torch.stack((even * cos - odd * sin, odd * cos + even * sin), dim=-1).flatten(-2)


class Attention(nn.Module):
    def __init__(self, width: int, heads: int, head_width: int) -> None:
        super().__init__()
        self.heads = heads
        self.rotary_embed = Rotary(head_width)
        self.norm = RMSNorm(width)
        self.to_qkv = nn.Linear(width, heads * head_width * 3, bias=False)
        self.to_gates = nn.Linear(width, heads)
        self.to_out = nn.Sequential(nn.Linear(heads * head_width, width, bias=False))

    def forward(self, x: Tensor) -> Tensor:
        x = self.norm(x)
        query, key, value = self.to_qkv(x).unflatten(-1, (3, self.heads, -1)).permute(2, 0, 3, 1, 4)
        heard = functional.scaled_dot_product_attention(
            self.rotary_embed(query), self.rotary_embed(key), value
        )
        gates = self.to_gates(x).sigmoid().transpose(1, 2)[..., None]
        joined: Tensor = self.to_out((heard * gates).transpose(1, 2).flatten(-2))
        return joined


class FeedForward(nn.Module):
    def __init__(self, width: int) -> None:
        super().__init__()
        self.net = nn.Sequential(
            RMSNorm(width),
            nn.Linear(width, width * GROWTH),
            nn.GELU(),
            nn.Identity(),
            nn.Linear(width * GROWTH, width),
        )

    def forward(self, x: Tensor) -> Tensor:
        changed: Tensor = self.net(x)
        return changed


class Transformer(nn.Module):
    def __init__(self, width: int, heads: int, head_width: int) -> None:
        super().__init__()
        block = nn.ModuleList([Attention(width, heads, head_width), FeedForward(width)])
        self.layers = nn.ModuleList([block])

    def forward(self, x: Tensor) -> Tensor:
        for block in self.layers:
            assert isinstance(block, nn.ModuleList)
            for change in block:
                x = change(x) + x
        return x


class BandSplit(nn.Module):
    def __init__(self, width: int, sizes: list[int]) -> None:
        super().__init__()
        self.sizes = sizes
        self.to_features = nn.ModuleList(
            nn.Sequential(RMSNorm(size), nn.Linear(size, width)) for size in sizes
        )

    def forward(self, x: Tensor) -> Tensor:
        bands = zip(torch.split(x, self.sizes, dim=-1), self.to_features, strict=True)
        return torch.stack([layer(band) for band, layer in bands], dim=-2)


class MaskEstimator(nn.Module):
    def __init__(self, width: int, sizes: list[int]) -> None:
        super().__init__()
        self.to_freqs = nn.ModuleList(
            nn.Sequential(
                nn.Sequential(
                    nn.Linear(width, width * GROWTH),
                    nn.Tanh(),
                    nn.Linear(width * GROWTH, size * 2),
                ),
                nn.GLU(dim=-1),
            )
            for size in sizes
        )

    def forward(self, x: Tensor) -> Tensor:
        bands = zip(x.unbind(dim=-2), self.to_freqs, strict=True)
        return torch.cat([layer(band) for band, layer in bands], dim=-1)


class BandSplitRoformer(nn.Module):
    def __init__(
        self,
        stems: int = 6,
        width: int = 256,
        depth: int = 12,
        heads: int = 8,
        head_width: int = 64,
    ) -> None:
        super().__init__()
        sizes = [2 * CHANNELS * band for band in BANDS]
        self.band_split = BandSplit(width, sizes)
        self.layers = nn.ModuleList(
            nn.ModuleList(Transformer(width, heads, head_width) for _ in ("time", "bands"))
            for _ in range(depth)
        )
        self.final_norm = RMSNorm(width)
        self.mask_estimators = nn.ModuleList(MaskEstimator(width, sizes) for _ in range(stems))

    def halve(self) -> Self:
        for part in (self.layers, self.final_norm, self.mask_estimators):
            part.half()
        return self

    def forward(self, song: Tensor) -> Tensor:
        window = torch.hann_window(FFT_SIZE, device=song.device)
        spectrum = torch.stft(song, FFT_SIZE, HOP, window=window, return_complex=True)
        x = self.band_split(torch.view_as_real(spectrum).permute(2, 1, 0, 3).flatten(1))
        x = x.to(self.final_norm.gamma.dtype)
        for pair in self.layers:
            assert isinstance(pair, nn.ModuleList)
            along_time, along_bands = pair
            x = along_time(x.transpose(0, 1)).transpose(0, 1)
            x = along_bands(x)
        x = self.final_norm(x)
        stems = [
            torch.istft(
                spectrum * _gains(estimate(x)), FFT_SIZE, HOP, window=window, length=song.shape[-1]
            )
            for estimate in self.mask_estimators
        ]
        return torch.stack(stems)


def _gains(mask: Tensor) -> Tensor:
    parts = mask.float().reshape(len(mask), -1, CHANNELS, 2).permute(2, 1, 0, 3)
    return torch.view_as_complex(parts.contiguous())
