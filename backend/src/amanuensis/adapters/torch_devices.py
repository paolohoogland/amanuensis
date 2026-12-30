import torch

from amanuensis.device import Device


def detect_devices() -> frozenset[Device]:
    found = set()
    if torch.cuda.is_available():
        found.add(Device.CUDA)
    if torch.backends.mps.is_available():
        found.add(Device.MPS)
    return frozenset(found)
