import type { Speed } from './speed'
import { openReader, type Reader } from './stretch'
import type { Wave } from './wave'

export type Player = {
  duration: number
  play(): Promise<void>
  pause(): void
  seek(time: number): Promise<void>
  position(): number
  playing(): boolean
  speed(): Speed
  setSpeed(speed: Speed): Promise<void>
  setVolume(track: string, volume: number): void
  close(): void
}

type Run = {
  from: number
  speed: Speed
  read: Reader
  startedAt: number | null
  sources: Set<AudioBufferSourceNode>
}

const PIECE_SECONDS = 1
const AHEAD_SECONDS = 4
const CHECK_MS = 500
const LEAD_SECONDS = 0.05
const FADE_SECONDS = 0.01

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms))

export function createPlayer(
  context: AudioContext,
  tracks: { name: string; wave: Wave }[],
): Player {
  const { rate } = tracks[0].wave
  const duration = Math.max(...tracks.map(({ wave }) => wave.frames)) / rate
  const gains = new Map(tracks.map(({ name }) => [name, context.createGain()]))
  gains.forEach((gain) => gain.connect(context.destination))
  const volumes = new Map(tracks.map(({ name }) => [name, 1]))
  let run: Run | null = null
  let offset = 0
  let speed: Speed = 1

  async function playPiece(current: Run, index: number) {
    const pieces = await current.read([...volumes.values()])
    if (run !== current) {
      return
    }
    current.startedAt ??= context.currentTime + LEAD_SECONDS
    const at = current.startedAt + index * PIECE_SECONDS
    tracks.forEach(({ name }, track) => startSource(current, gains.get(name)!, pieces[track], at))
  }

  function startSource(
    current: Run,
    gain: GainNode,
    channels: Float32Array<ArrayBuffer>[],
    at: number,
  ) {
    if (channels[0].length === 0) {
      return
    }
    const source = context.createBufferSource()
    source.buffer = context.createBuffer(channels.length, channels[0].length, rate)
    channels.forEach((samples, channel) => source.buffer!.copyToChannel(samples, channel))
    source.connect(gain)
    source.addEventListener('ended', () => current.sources.delete(source))
    source.start(at)
    current.sources.add(source)
  }

  async function keepAhead(current: Run) {
    for (let index = 1; current.from + index * PIECE_SECONDS * current.speed < duration; index++) {
      while (run === current && index * PIECE_SECONDS - elapsed(current) > AHEAD_SECONDS) {
        await sleep(CHECK_MS)
      }
      if (run !== current) {
        return
      }
      await playPiece(current, index)
    }
  }

  function elapsed({ startedAt }: Run): number {
    return startedAt === null ? 0 : Math.max(0, context.currentTime - startedAt)
  }

  function position(): number {
    return run === null ? offset : Math.min(duration, run.from + elapsed(run) * run.speed)
  }

  async function start() {
    const read = openReader(
      tracks.map(({ wave }) => wave),
      Math.round(offset * rate),
      PIECE_SECONDS * rate,
      speed,
    )
    const current: Run = { from: offset, speed, read, startedAt: null, sources: new Set() }
    run = current
    await playPiece(current, 0)
    void keepAhead(current)
  }

  function pause() {
    offset = position()
    run?.sources.forEach((source) => source.stop())
    run = null
  }

  async function restart(change: () => void) {
    const playing = run !== null
    pause()
    change()
    if (playing) {
      await start()
    }
  }

  return {
    duration,
    position,
    playing: () => run !== null,
    speed: () => speed,
    pause,
    async play() {
      if (run !== null) {
        return
      }
      if (offset >= duration) {
        offset = 0
      }
      await Promise.all([context.resume(), start()])
    },
    seek: (time) =>
      restart(() => {
        offset = Math.min(Math.max(time, 0), duration)
      }),
    setSpeed: (value) =>
      restart(() => {
        speed = value
      }),
    setVolume(track, volume) {
      volumes.set(track, volume)
      gains.get(track)?.gain.setTargetAtTime(volume, context.currentTime, FADE_SECONDS)
    },
    close() {
      pause()
      void context.close()
    },
  }
}
