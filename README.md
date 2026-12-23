# Amanuensis

Music splitter and tab transcriber.

## Setup

Transcription uses [MuScriptor](https://github.com/muscriptor/muscriptor), whose weights are gated and licensed CC BY-NC 4.0 (non-commercial).

1. Accept the license on the [model page](https://huggingface.co/MuScriptor/muscriptor-medium).
2. Log in with `uvx hf auth login`.
3. Run `make install`, then `make dev`.

The transcription weights (1.2 GB) download on the first transcription.

Separation uses [BS-RoFormer-SW](https://huggingface.co/FractalSurfer/BS-RoFormer-SW-6stem), whose weights (0.7 GB) state no license. They download on the first upload.
