import pytest
import torch

from amanuensis.adapters.torch_devices import detect_devices
from amanuensis.device import Device


@pytest.mark.parametrize(
    ("cuda", "mps", "found"),
    [(True, False, {Device.CUDA}), (False, True, {Device.MPS}), (False, False, set())],
)
def test_finds_the_devices_torch_can_use(
    monkeypatch: pytest.MonkeyPatch, cuda: bool, mps: bool, found: set[Device]
) -> None:
    monkeypatch.setattr(torch.cuda, "is_available", lambda: cuda)
    monkeypatch.setattr(torch.backends.mps, "is_available", lambda: mps)

    assert detect_devices() == found
