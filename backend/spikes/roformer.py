from collections.abc import Iterator
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np
import torch
import yaml
from torch import Tensor, nn
from torch.nn import functional

RATE = 44100
CHANNELS = 2


class _Loader(yaml.SafeLoader):
    pass


_Loader.add_constructor(
    "tag:yaml.org,2002:python/tuple", lambda loader, node: tuple(loader.construct_sequence(node))
)


class RMSNorm(nn.Module):
    def __init__(self, dim: int) -> None:
        super().__init__()
        self.scale = dim**0.5
        self.gamma = nn.Parameter(torch.ones(dim))

    def forward(self, x: Tensor) -> Tensor:
        return (
            functional.normalize(x.float(), dim=-1).to(self.gamma.dtype) * self.scale * self.gamma
        )


class Rotary(nn.Module):
    def __init__(self, dim: int) -> None:
        super().__init__()
        self.freqs = nn.Parameter(1 / 10000 ** (torch.arange(0, dim, 2) / dim))

    def forward(self, x: Tensor) -> Tensor:
        angles = torch.arange(x.shape[-2], device=x.device)[:, None] * self.freqs
        cos, sin = angles.cos().to(x.dtype), angles.sin().to(x.dtype)
        even, odd = x[..., 0::2], x[..., 1::2]
        return torch.stack((even * cos - odd * sin, odd * cos + even * sin), dim=-1).flatten(-2)


class Attention(nn.Module):
    def __init__(self, dim: int, heads: int, dim_head: int) -> None:
        super().__init__()
        self.heads = heads
        self.rotary_embed = Rotary(dim_head)
        self.norm = RMSNorm(dim)
        self.to_qkv = nn.Linear(dim, heads * dim_head * 3, bias=False)
        self.to_gates = nn.Linear(dim, heads)
        self.to_out = nn.Sequential(nn.Linear(heads * dim_head, dim, bias=False))

    def forward(self, x: Tensor) -> Tensor:
        x = self.norm(x)
        q, k, v = self.to_qkv(x).unflatten(-1, (3, self.heads, -1)).permute(2, 0, 3, 1, 4)
        heard = functional.scaled_dot_product_attention(
            self.rotary_embed(q), self.rotary_embed(k), v
        )
        gated = heard * self.to_gates(x).sigmoid().transpose(1, 2)[..., None]
        return self.to_out(gated.transpose(1, 2).flatten(-2))


class FeedForward(nn.Module):
    def __init__(self, dim: int) -> None:
        super().__init__()
        self.net = nn.Sequential(
            RMSNorm(dim), nn.Linear(dim, dim * 4), nn.GELU(), nn.Identity(), nn.Linear(dim * 4, dim)
        )

    def forward(self, x: Tensor) -> Tensor:
        return self.net(x)


class Transformer(nn.Module):
    def __init__(self, dim: int, depth: int, heads: int, dim_head: int, norm: bool) -> None:
        super().__init__()
        self.layers = nn.ModuleList(
            nn.ModuleList([Attention(dim, heads, dim_head), FeedForward(dim)]) for _ in range(depth)
        )
        self.norm = RMSNorm(dim) if norm else nn.Identity()

    def forward(self, x: Tensor) -> Tensor:
        for attention, feed_forward in self.layers:
            x = attention(x) + x
            x = feed_forward(x) + x
        return self.norm(x)


class BandSplit(nn.Module):
    def __init__(self, dim: int, widths: list[int]) -> None:
        super().__init__()
        self.widths = widths
        self.to_features = nn.ModuleList(
            nn.Sequential(RMSNorm(width), nn.Linear(width, dim)) for width in widths
        )

    def forward(self, x: Tensor) -> Tensor:
        bands = zip(x.split(self.widths, dim=-1), self.to_features, strict=True)
        return torch.stack([layer(band) for band, layer in bands], dim=-2)


class MaskEstimator(nn.Module):
    def __init__(self, dim: int, widths: list[int], hidden_layers: int, expansion: int) -> None:
        super().__init__()
        self.to_freqs = nn.ModuleList(
            nn.Sequential(_mlp(dim, width * 2, dim * expansion, hidden_layers), nn.GLU(dim=-1))
            for width in widths
        )

    def forward(self, x: Tensor) -> Tensor:
        bands = zip(x.unbind(dim=-2), self.to_freqs, strict=True)
        return torch.cat([layer(band) for band, layer in bands], dim=-1)


def _mlp(dim: int, out: int, hidden: int, hidden_layers: int) -> nn.Sequential:
    sizes = [dim, *[hidden] * hidden_layers, out]
    layers: list[nn.Module] = []
    for before, after in pairwise(sizes):
        layers += [nn.Linear(before, after), nn.Tanh()]
    return nn.Sequential(*layers[:-1])


class Roformer(nn.Module):
    def __init__(self, model: dict[str, Any]) -> None:
        super().__init__()
        self.n_fft, self.hop = model["stft_n_fft"], model["stft_hop_length"]
        mel = "num_bands" in model
        bands = _mel_bands(model) if mel else _split_bands(model["freqs_per_bands"])
        self.register_buffer("bins", torch.cat(bands), persistent=False)
        counts = torch.zeros(self.n_fft // 2 + 1).index_add_(
            0, self.bins, torch.ones(len(self.bins))
        )
        self.register_buffer("overlaps", counts, persistent=False)
        widths = [2 * CHANNELS * len(band) for band in bands]
        dim, heads, dim_head = model["dim"], model["heads"], model["dim_head"]
        self.layers = nn.ModuleList(
            nn.ModuleList(
                Transformer(dim, model[f"{axis}_transformer_depth"], heads, dim_head, norm=mel)
                for axis in ("time", "freq")
            )
            for _ in range(model["depth"])
        )
        self.final_norm = nn.Identity() if mel else RMSNorm(dim)
        self.band_split = BandSplit(dim, widths)
        hidden = model["mask_estimator_depth"] - (0 if mel else 1)
        self.mask_estimators = nn.ModuleList(
            MaskEstimator(dim, widths, hidden, model.get("mlp_expansion_factor", 4))
            for _ in range(model.get("num_stems", 1))
        )

    def forward(self, audio: Tensor) -> Tensor:
        window = torch.hann_window(self.n_fft, device=audio.device)
        spectrum = torch.stft(audio, self.n_fft, self.hop, window=window, return_complex=True)
        heard = spectrum[:, self.bins]
        x = torch.view_as_real(heard).permute(2, 1, 0, 3).flatten(1)[None]
        x = self.band_split(x).to(next(self.layers.parameters()).dtype)
        for along_time, along_bands in self.layers:
            x = along_time(x[0].transpose(0, 1)).transpose(0, 1)[None]
            x = along_bands(x[0])[None]
        x = self.final_norm(x)
        stems = [
            self._masked(spectrum, estimate(x)[0], window, audio.shape[-1])
            for estimate in self.mask_estimators
        ]
        return torch.stack(stems)

    def _masked(self, spectrum: Tensor, mask: Tensor, window: Tensor, length: int) -> Tensor:
        parts = mask.float().unflatten(-1, (len(self.bins), CHANNELS, 2)).permute(2, 1, 0, 3)
        gains = torch.zeros((*spectrum.shape, 2), device=mask.device)
        gains.index_add_(1, self.bins, parts.contiguous())
        gains = torch.view_as_complex(gains / self.overlaps[None, :, None, None])
        return torch.istft(spectrum * gains, self.n_fft, self.hop, window=window, length=length)


def _split_bands(widths: tuple[int, ...]) -> list[Tensor]:
    return list(torch.arange(sum(widths)).split(list(widths)))


def _mel_bands(model: dict[str, Any]) -> list[Tensor]:
    from librosa import filters

    rate, size, bands = model["sample_rate"], model["stft_n_fft"], model["num_bands"]
    bank = filters.mel(sr=rate, n_fft=size, n_mels=bands)
    bank[0, 0] = bank[-1, -1] = 1.0
    return [torch.from_numpy(np.flatnonzero(band > 0)) for band in bank]


class RoformerSeparator:
    def __init__(
        self,
        weights: Path,
        config: Path,
        device: str,
        overlap: float = 2,
        half: bool = False,
        chunk: int | None = None,
    ) -> None:
        settings = yaml.load(config.read_text(), _Loader)
        self.stems: list[str] = (
            [settings["training"]["target_instrument"]]
            if settings["training"].get("target_instrument")
            else list(settings["training"]["instruments"])
        )
        self._chunk = chunk or settings["audio"]["chunk_size"]
        self._overlap = overlap
        self._device = device
        state = torch.load(weights, map_location="cpu", weights_only=True)
        for wrapper in ("state_dict", "state", "model"):
            state = state.get(wrapper, state)
        self._model = Roformer(settings["model"])
        self._model.load_state_dict(state)
        self._model.eval().to(device)
        if half:
            self._model.layers.half()
            self._model.final_norm.half()
            self._model.mask_estimators.half()

    @torch.inference_mode()
    def separate(self, mix: np.ndarray) -> dict[str, np.ndarray]:
        step = int(self._chunk / self._overlap)
        margin = self._chunk - step
        audio = torch.from_numpy(np.asarray(mix, dtype=np.float32).T.copy())
        rest = -(audio.shape[-1] + 2 * margin - self._chunk) % step
        padded = functional.pad(audio, (margin, margin + rest))
        weight = torch.hann_window(self._chunk + 2, periodic=False)[1:-1]
        total = torch.zeros((len(self.stems), *padded.shape))
        weights = torch.zeros(padded.shape[-1])
        for start in _starts(padded.shape[-1], self._chunk, step):
            part = slice(start, start + self._chunk)
            total[..., part] += self._model(padded[:, part].to(self._device)).cpu() * weight
            weights[part] += weight
        stems = (total / weights.clamp(min=1e-8))[..., margin : margin + audio.shape[-1]]
        return {name: stem.numpy().T for name, stem in zip(self.stems, stems, strict=True)}


def _starts(length: int, chunk: int, step: int) -> Iterator[int]:
    return iter(range(0, length - chunk + 1, step))
