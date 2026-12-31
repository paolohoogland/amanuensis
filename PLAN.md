# Amanuensis — Plan

Audio file → separated stems (guitar, bass, drums, vocals, …) in a web mixer with mute/solo → tablature for guitar 1, guitar 2 and bass that follows the music.

## Stack

| Concern | Choice | Why |
|---|---|---|
| Backend | Python 3.11, FastAPI, managed with `uv` | ML ecosystem is Python; `uv.lock` gives identical envs on Mac and WSL |
| Stem separation | BS-RoFormer-SW | 6 stems, much cleaner than Demucs on our songs |
| Guitar 1 / 2 / 3 | Our own code | Splits by stereo position, chosen per section of 10 s, without losing sound |
| Audio → notes | `filobass` (bass), `guitar-fl` (guitar) | One small model per instrument, each listening to its own stem |
| Beats | `beat-this`, then our own bar grid | Finds beats and downbeats; handles songs that change time signature |
| Notes → tab | Our own code (fingering, score, tuning choice) | Pure logic, fully TDD |
| Tab output | alphaTex | Drawn in the browser by alphaTab |
| Frontend | Vite + React + TypeScript, Vitest | Web Audio player with one shared clock, alphaTab for tabs |
| Quality | pytest, ruff, mypy / Vitest, ESLint | |

Python is pinned to 3.11. Demucs `htdemucs_6s` stays in the code, unused, as the fallback separator.

## Architecture (ports & adapters)

```
backend/src/amanuensis/
  domain/            Pitch, Note, Tuning, Instrument, BeatScores              (pure, no I/O)
  adapters/          RoformerSeparator, DemucsSeparator, SpecialistTranscriber, BeatThisTracker
  separation.py      SeparationService: uploads, stems, background, the songs kept on disk
  transcription.py   TranscriptionService: stem → notes
  tabs.py            TabService: notes + bar grid → tab
  guitar_split.py    guitar_places.py finds the guitars, guitar_sections.py and third_sound.py follow them
                     per section, guitar_unmix.py separates them, missing_bass.py returns lost bass
  bar_grid.py        beats → bars, with bar_path.py and double_time.py
  score.py           notes + bars → playable tab, with fingering.py and tuning_choice.py
  api.py, main.py    routes and wiring
frontend/src/
  api.ts             typed client, with poll.ts and retry.ts for lost connections
  mixer/             player, mute / solo / volume
  tab/               alphaTab viewer that follows the player, choice of the tab to write
```

- Services receive their models through Protocols (`Separator`, `Transcriber`, `BeatTracker`), so they are unit-tested with fakes and any model can be swapped.
- Adapters wrapping models get tests marked `slow`, run with `make test-all`.

## Mac ⇄ WSL

- `uv` + `.python-version` + committed `uv.lock` → same dependencies on both machines.
- Device resolution `cuda → mps → cpu`, overridable with `AMANUENSIS_DEVICE`.
- `.gitattributes` forces LF line endings.
- On WSL clone into the Linux filesystem (`~/dev/...`), not `/mnt/c` — much faster I/O.
- WSL GPU: NVIDIA driver on Windows with WSL CUDA support; nothing CUDA installed inside WSL besides the torch wheel.
- System deps: `brew install uv ffmpeg` (Mac), `apt install ffmpeg` + uv installer (WSL).
- Songs and stems live in a gitignored data dir, configurable with `AMANUENSIS_DATA_DIR`. Only the five newest songs are kept.
- A `Makefile` exposes the same commands on both: `make install`, `make dev`, `make check`, `make test-all`.

## Git workflow

- Conventional Commits: `feat:`, `fix:`, `test:`, `refactor:`, `chore:`, `docs:`, `build:`.
- One branch per feature, merged into `main` with `--no-ff` so each one is visible in history.
- Every commit passes `make check`.

## Done

- [x] Upload, separation, silent stems hidden in a background track
- [x] Mixer: mute, solo, volume, seek, restart, all stems on one clock
- [x] Guitar 1 / guitar 2 split
- [x] Tabs for guitar and bass, written on demand, with bars, time signatures and tempo
- [x] Tab that follows the music, with click to seek
- [x] Standard and drop D, chosen automatically
- [x] Dark mode, retry after a lost connection
- [x] Old songs deleted automatically

## Next

1. Button to choose the tuning, then more tunings (half a step down, …)
2. Progress while separating, and a cancel button
3. Export: Guitar Pro, MIDI
4. YouTube links (`yt-dlp`)
5. Waveforms in the mixer
6. Visual redesign, last

To check: the new guitar split on WSL, the mixer on WSL and in Safari.

## Parked

- Remember songs when the backend restarts, with a list to reopen or delete them
- "Free time" button for songs without a steady tempo
- x/8 time signatures
- Fewer extra notes in the tabs of songs with a lot of echo
- Bends, slides and hammer-ons

## Before hosting

- BS-RoFormer-SW has no stated licence: get one, or go back to Demucs (MIT).

## Known limits

- Tabs need manual cleanup.
- Two guitars that share the same place in the stereo field, or one guitar heard on both sides, can't be split cleanly.
- Separation takes about 1.7 s per second of music on an M2 Mac: about 7 minutes for a 4-minute song.
