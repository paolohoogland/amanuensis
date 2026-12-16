# Amanuensis

Music splitter and tab transcriber.

## Setup

Transcription uses [MuScriptor](https://github.com/muscriptor/muscriptor), whose weights are gated and licensed CC BY-NC 4.0 (non-commercial).

1. Accept the license on the [model page](https://huggingface.co/MuScriptor/muscriptor-medium).
2. Log in with `uvx hf auth login`.
3. Run `make install`, then `make dev`.

The weights (1.2 GB) download on the first transcription.
