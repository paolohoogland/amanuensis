import argparse
import html
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

RATE = 44100
SECONDS = 30
START = 0.35
PARTS = ("guitar", "bass")
CHOSEN = {
    "guitar": {
        "notes today": ("muscriptor-medium", "mix"),
        "notes new": ("guitar-fl 0.4", "sw"),
    },
    "bass": {
        "notes today": ("muscriptor-medium", "mix"),
        "notes new": ("filobass_20000_iterations 0.2", "sw"),
    },
}
HARMONICS = (1.0, 0.5, 0.3, 0.2, 0.1)
PAGE = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>Stem comparison</title>
<style>
:root { color-scheme: light dark; font: 16px/1.5 system-ui, sans-serif }
body { max-width: 60rem; margin: 2rem auto; padding: 0 1rem }
section { border-top: 1px solid #8886; padding: 1rem 0 }
h2 { font-size: 1.1rem; margin: 0 0 .5rem }
.row { display: flex; flex-wrap: wrap; gap: .5rem; align-items: center }
button { font: inherit; padding: .4rem .8rem; border: 1px solid #888; border-radius: .4rem;
  background: none; color: inherit; cursor: pointer }
button[aria-pressed=true] { background: #2563eb; border-color: #2563eb; color: #fff }
input { width: 100%; margin-top: .75rem }
</style>
<h1>Stem comparison</h1>
<p>Press play, then switch versions while it plays. The position is kept.</p>
<main></main>
<script>
const songs = SONGS
const main = document.querySelector('main')
let playing = null
for (const { name, versions } of songs) {
  const card = document.createElement('section')
  const title = document.createElement('h2')
  title.textContent = name
  const row = document.createElement('div')
  row.className = 'row'
  const play = document.createElement('button')
  play.textContent = 'Play'
  const seek = document.createElement('input')
  Object.assign(seek, { type: 'range', min: 0, max: LENGTH, step: 0.1, value: 0 })
  seek.setAttribute('aria-label', `Position in ${name}`)
  const audio = new Audio()
  audio.loop = true
  audio.preload = 'none'
  const buttons = versions.map(({ label, file }) => {
    const button = document.createElement('button')
    button.textContent = label
    button.onclick = () => choose(file, button)
    return button
  })
  const choose = (file, button) => {
    const [at, running] = [Number(seek.value), !audio.paused]
    audio.src = file
    audio.onloadedmetadata = () => { audio.currentTime = at }
    if (running) audio.play()
    for (const other of buttons) other.setAttribute('aria-pressed', other === button)
  }
  play.onclick = () => {
    if (!audio.paused) return audio.pause()
    if (playing && playing !== audio) playing.pause()
    playing = audio
    audio.play()
  }
  audio.onplay = () => { play.textContent = 'Pause' }
  audio.onpause = () => { play.textContent = 'Play' }
  audio.ontimeupdate = () => { seek.value = audio.currentTime }
  seek.oninput = () => { audio.currentTime = Number(seek.value) }
  row.append(play, ...buttons)
  card.append(title, row, seek)
  main.append(card)
  choose(versions[0].file, buttons[0])
}
</script>
</html>
"""


def cut(songs: Path, bench: Path) -> None:
    for path in sorted(songs.iterdir()):
        if path.suffix.lower() not in {".mp3", ".flac", ".wav"}:
            continue
        target = bench / "songs" / "own" / path.stem / "mix.wav"
        if target.exists():
            continue
        with sf.SoundFile(path) as file:
            size = min(file.frames, SECONDS * file.samplerate)
            file.seek(min(int(file.frames * START), file.frames - size))
            audio, rate = file.read(size, dtype="float32", always_2d=True), file.samplerate
        if rate != RATE:
            audio = resample_poly(audio, RATE, rate, axis=0).astype(np.float32)
        stereo = np.repeat(audio, 2, axis=1) if audio.shape[1] == 1 else audio[:, :2]
        target.parent.mkdir(parents=True)
        sf.write(target, stereo, RATE, subtype="FLOAT")
        print(f"cut {path.name}")


def played(notes: list[tuple[float, float, int]]) -> np.ndarray:
    sound = np.zeros(SECONDS * RATE + RATE)
    for start, end, pitch in notes:
        times = np.arange(int(min(end - start, 4.0) * RATE) + RATE // 50) / RATE
        base = 440 * 2 ** ((pitch - 69) / 12)
        tone = sum(
            level * np.sin(2 * np.pi * base * (index + 1) * times)
            for index, level in enumerate(HARMONICS)
        )
        fade = np.minimum(1, np.minimum(times / 0.004, (times[-1] - times) / 0.02))
        first = int(start * RATE)
        room = sound[first : first + len(times)]
        room += (tone * np.exp(-2.5 * times) * fade)[: len(room)]
    return (0.4 * sound / max(np.abs(sound).max(), 1e-9))[: SECONDS * RATE]


def build(bench: Path, page: Path, models: dict[str, str]) -> None:
    songs = []
    for song in sorted((bench / "songs" / "own").iterdir()):
        sources = {"Full song": song / "mix.wav"} | {
            f"{part.capitalize()}: {label}": bench
            / "stems"
            / model
            / "own"
            / song.name
            / f"{part}.wav"
            for part in PARTS
            for model, label in models.items()
        }
        versions = []
        for label, source in sources.items():
            if not source.exists():
                continue
            name = f"{song.name}-{label.lower().replace(': ', '-').replace(' ', '-')}.flac"
            audio, rate = sf.read(source, dtype="float32", always_2d=True)
            page.mkdir(parents=True, exist_ok=True)
            sf.write(page / name, np.clip(audio, -1, 1), rate, subtype="PCM_16")
            versions.append({"label": label, "file": name})
        for part, methods in CHOSEN.items():
            for label, (how, source_name) in methods.items():
                found = bench / "notes" / how / source_name / "own" / song.name / f"{part}.json"
                if not found.exists():
                    continue
                notes = json.loads(found.read_text())["notes"]
                name = f"{song.name}-{part}-{label.replace(' ', '-')}.flac"
                sf.write(page / name, played(notes), RATE, subtype="PCM_16")
                title = f"{part.capitalize()} {label} ({len(notes)})"
                versions.append({"label": title, "file": name})
        songs.append({"name": html.escape(song.name), "versions": versions})
    text = PAGE.replace("SONGS", json.dumps(songs)).replace("LENGTH", str(SECONDS))
    (page / "index.html").write_text(text)
    print(page / "index.html")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("bench", type=Path)
    parser.add_argument("--cut", type=Path, help="folder of whole songs to take excerpts from")
    parser.add_argument("--page", type=Path)
    parser.add_argument("--models", nargs="+", default=["htdemucs_6s=today", "sw=new"])
    args = parser.parse_args()
    if args.cut:
        cut(args.cut, args.bench)
    if args.page:
        build(args.bench, args.page, dict(model.split("=") for model in args.models))


if __name__ == "__main__":
    main()
