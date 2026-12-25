import argparse
import shutil
from pathlib import Path

import torch
from huggingface_hub import hf_hub_download
from safetensors import safe_open
from safetensors.torch import save_file

KEPT_WHOLE = "condition_provider"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("size")
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    repo = f"MuScriptor/muscriptor-{args.size}"
    config, weights = (hf_hub_download(repo, name) for name in ("config.json", "model.safetensors"))
    with safe_open(weights, "pt") as file:
        names = file.keys()
        state = {
            name: tensor
            if name.startswith(KEPT_WHOLE) or not tensor.is_floating_point()
            else tensor.to(torch.float16)
            for name in names
            for tensor in [file.get_tensor(name)]
        }
    args.target.mkdir(parents=True, exist_ok=True)
    save_file(state, args.target / "model.safetensors")
    shutil.copy(config, args.target / "config.json")
    print(
        f"{len(state)} tensors, {(args.target / 'model.safetensors').stat().st_size / 1e9:.1f} GB"
    )


if __name__ == "__main__":
    main()
