import { AlphaTabApi, LayoutMode, PlayerMode, ScrollMode, type model, type synth } from '@coderline/alphatab'

const audio = document.querySelector<HTMLAudioElement>('#audio')!
const report = document.querySelector<HTMLElement>('#drift')!
const api = new AlphaTabApi(document.querySelector<HTMLElement>('#tab')!, {
  display: { layoutMode: LayoutMode.Page },
  player: {
    playerMode: PlayerMode.EnabledExternalMedia,
    enableCursor: true,
    enableAnimatedBeatCursor: true,
    enableUserInteraction: true,
    scrollMode: ScrollMode.Continuous,
    scrollElement: 'main',
    scrollOffsetY: -10,
  },
})

const handler: synth.IExternalMediaHandler = {
  get backingTrackDuration() {
    return Number.isFinite(audio.duration) ? audio.duration * 1000 : 0
  },
  get playbackRate() {
    return audio.playbackRate
  },
  set playbackRate(value) {
    audio.playbackRate = value
  },
  get masterVolume() {
    return audio.volume
  },
  set masterVolume(value) {
    audio.volume = value
  },
  seekTo(time) {
    audio.currentTime = time / 1000
  },
  play() {
    if (audio.paused) void audio.play()
  },
  pause() {
    if (!audio.paused) audio.pause()
  },
}

function output(): synth.IExternalMediaSynthOutput | undefined {
  return api.player?.output as synth.IExternalMediaSynthOutput | undefined
}

api.playerReady.on(() => {
  const current = output()
  if (current) current.handler = handler
})

function follow() {
  output()?.updatePosition(audio.currentTime * 1000)
  if (!audio.paused) requestAnimationFrame(follow)
}

audio.addEventListener('play', () => {
  api.play()
  requestAnimationFrame(follow)
})
audio.addEventListener('pause', () => api.pause())
audio.addEventListener('seeked', () => output()?.updatePosition(audio.currentTime * 1000))

const drifts: number[] = []

function expected(beat: model.Beat): number | undefined {
  const points = api.score?.exportFlatSyncPoints() ?? []
  const bar = beat.voice.bar.index
  const start = points.find((point) => point.barIndex === bar)
  const end = points.find((point) => point.barIndex === bar + 1)
  if (!start || !end) return undefined
  const beats = beat.voice.beats.length
  return start.millisecondOffset + ((end.millisecondOffset - start.millisecondOffset) * beat.index) / beats
}

api.playedBeatChanged.on((beat) => {
  const target = expected(beat)
  if (audio.paused || target === undefined) return
  drifts.push(audio.currentTime * 1000 - target)
  const sorted = drifts.map(Math.abs).sort((a, b) => a - b)
  const median = sorted[Math.floor(sorted.length / 2)]
  report.textContent = `beat drift: last ${drifts.at(-1)!.toFixed(0)} ms, median |${median.toFixed(0)}| ms, max |${sorted.at(-1)!.toFixed(0)}| ms over ${drifts.length} beats`
})

document.querySelector<HTMLInputElement>('#audio-file')!.addEventListener('change', (event) => {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (file) audio.src = URL.createObjectURL(file)
})

document.querySelector<HTMLInputElement>('#tex-file')!.addEventListener('change', async (event) => {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (file) {
    drifts.length = 0
    api.tex(await file.text())
  }
})
