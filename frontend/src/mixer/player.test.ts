import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPlayer } from './player'
import type { Wave } from './wave'

const RATE = 100

class FakeContext {
  currentTime = 0
  destination = {}
  started: { track: number; at: number; sample: number; stop: ReturnType<typeof vi.fn> }[] = []
  gains: { connect: () => void; gain: { setTargetAtTime: ReturnType<typeof vi.fn> } }[] = []
  resume = vi.fn(async () => {})
  close = vi.fn(async () => {})

  createGain() {
    const gain = { connect: () => {}, gain: { setTargetAtTime: vi.fn() } }
    this.gains.push(gain)
    return gain
  }

  createBuffer() {
    return { samples: [] as number[], copyToChannel(data: Float32Array) { this.samples = [...data] } }
  }

  createBufferSource() {
    const stop = vi.fn()
    const source = {
      buffer: null as null | { samples: number[] },
      track: -1,
      stop,
      connect: (gain: FakeContext['gains'][number]) => {
        source.track = this.gains.indexOf(gain)
      },
      addEventListener: () => {},
      start: (at: number) => {
        this.started.push({ track: source.track, at, sample: source.buffer!.samples[0], stop })
      },
    }
    return source
  }
}

function wave(seconds: number): Wave {
  const frames = seconds * RATE
  return {
    rate: RATE,
    channels: 1,
    frames,
    read: async (frame, count) => [
      Float32Array.from({ length: Math.max(0, Math.min(count, frames - frame)) }, (_, i) => frame + i),
    ],
  }
}

function setup(seconds = 60, names = ['drums', 'bass']) {
  const context = new FakeContext()
  const player = createPlayer(
    context as unknown as AudioContext,
    names.map((name) => ({ name, wave: wave(seconds) })),
  )
  const advance = async (time: number) => {
    context.currentTime += time
    await vi.advanceTimersByTimeAsync(time * 1000)
  }
  return { context, player, advance }
}

describe('createPlayer', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => vi.useRealTimers())

  it('knows the length of the song', () => {
    expect(setup(60).player.duration).toBe(60)
  })

  it('starts every track at the same moment', async () => {
    const { context, player } = setup()

    await player.play()

    const [drums, bass] = context.started
    expect([drums.track, bass.track]).toEqual([0, 1])
    expect(drums.at).toBe(bass.at)
    expect(context.resume).toHaveBeenCalled()
  })

  it('joins the pieces without a gap', async () => {
    const { context, player, advance } = setup(60, ['drums'])

    await player.play()
    for (let second = 0; second < 5; second++) await advance(1)

    const [first, ...rest] = context.started
    expect(rest.length).toBeGreaterThanOrEqual(5)
    rest.forEach((piece, index) => {
      expect(piece.at - first.at).toBeCloseTo(index + 1)
      expect(piece.sample).toBe((index + 1) * RATE)
    })
  })

  it('prepares only the next few seconds', async () => {
    const { context, player, advance } = setup(60, ['drums'])

    await player.play()
    await advance(0)

    expect(context.started.length).toBeLessThanOrEqual(5)
  })

  it('follows the audio clock', async () => {
    const { player, advance } = setup()

    await player.play()
    await advance(3)

    expect(player.position()).toBeCloseTo(3, 0)
  })

  it('knows whether it is playing', async () => {
    const { player } = setup()
    expect(player.playing()).toBe(false)

    await player.play()
    expect(player.playing()).toBe(true)

    player.pause()
    expect(player.playing()).toBe(false)
  })

  it('pauses and goes on from the same place', async () => {
    const { context, player, advance } = setup(60, ['drums'])
    await player.play()
    await advance(3)

    player.pause()
    const paused = player.position()
    await advance(10)
    expect(player.position()).toBe(paused)
    expect(context.started.every((piece) => piece.stop.mock.calls.length === 1)).toBe(true)

    context.started = []
    await player.play()
    expect(context.started[0].sample).toBe(Math.round(paused * RATE))
  })

  it('jumps while playing', async () => {
    const { context, player } = setup()
    await player.play()
    context.started = []

    await player.seek(30)

    expect(context.started.slice(0, 2).map((piece) => piece.sample)).toEqual([3000, 3000])
    expect(player.position()).toBe(30)
  })

  it('jumps while paused without starting to play', async () => {
    const { context, player } = setup()

    await player.seek(30)

    expect(context.started).toEqual([])
    expect(player.position()).toBe(30)
  })

  it('plays only from the last of several quick jumps', async () => {
    const { context, player } = setup(60, ['drums'])
    await player.play()
    context.started = []

    await Promise.all([player.seek(10), player.seek(20), player.seek(30)])

    expect(context.started[0].sample).toBe(3000)
    expect(context.started.some((piece) => piece.sample < 3000)).toBe(false)
  })

  it('stays silent when paused before the first piece is ready', async () => {
    const { context, player } = setup()

    const starting = player.play()
    player.pause()
    await starting

    expect(context.started).toEqual([])
  })

  it('stops at the end, then plays again from the start', async () => {
    const { context, player, advance } = setup(3, ['drums'])
    await player.play()
    for (let second = 0; second < 5; second++) await advance(1)

    expect(player.position()).toBe(3)
    expect(context.started).toHaveLength(3)

    player.pause()
    context.started = []
    await player.play()
    expect(context.started[0].sample).toBe(0)
  })

  it.each([0.75, 0.5] as const)('plays the song at %sx', async (speed) => {
    const { context, player, advance } = setup(60, ['drums'])

    await player.setSpeed(speed)
    await player.play()
    for (let second = 0; second < 5; second++) await advance(1)

    expect(player.speed()).toBe(speed)
    expect(player.position()).toBeCloseTo(5 * speed, 0)
    context.started.forEach((piece, index) => {
      expect(piece.at - context.started[0].at).toBeCloseTo(index)
      expect(Math.abs(piece.sample - index * speed * RATE)).toBeLessThanOrEqual(2)
    })
  })

  it('changes speed while playing without losing its place', async () => {
    const { context, player, advance } = setup(60, ['drums'])
    await player.play()
    await advance(10)
    const position = player.position()
    const before = [...context.started]
    context.started = []

    await player.setSpeed(0.5)

    expect(before.every((piece) => piece.stop.mock.calls.length === 1)).toBe(true)
    expect(context.started[0].sample).toBe(Math.round(position * RATE))
    expect(player.playing()).toBe(true)
    await advance(4)
    expect(player.position()).toBeCloseTo(position + 2, 0)
  })

  it('changes speed while paused without starting to play', async () => {
    const { context, player } = setup()
    await player.seek(30)

    await player.setSpeed(0.5)

    expect(context.started).toEqual([])
    expect(player.position()).toBe(30)
  })

  it('plays a slow song to its end', async () => {
    const { context, player, advance } = setup(3, ['drums'])
    await player.setSpeed(0.5)
    await player.play()
    for (let second = 0; second < 5; second++) await advance(1)
    expect(player.position()).toBeLessThan(3)

    for (let second = 0; second < 5; second++) await advance(1)

    expect(player.position()).toBe(3)
    expect(context.started).toHaveLength(6)
  })

  it('changes the volume of one track', () => {
    const { context, player } = setup()

    player.setVolume('bass', 0.5)

    expect(context.gains[1].gain.setTargetAtTime).toHaveBeenCalledWith(0.5, 0, expect.any(Number))
    expect(context.gains[0].gain.setTargetAtTime).not.toHaveBeenCalled()
  })

  it('stops and frees the audio when closed', async () => {
    const { context, player } = setup()
    await player.play()

    player.close()

    expect(context.started.every((piece) => piece.stop.mock.calls.length === 1)).toBe(true)
    expect(context.close).toHaveBeenCalled()
  })
})
