import { describe, expect, it } from 'vitest'
import { openReader } from './stretch'
import type { Wave } from './wave'

const RATE = 44100

type Sound = (seconds: number) => number

const tone =
  (hertz: number): Sound =>
  (seconds) =>
    Math.sin(2 * Math.PI * hertz * seconds) / 2

const both =
  (first: Sound, second: Sound): Sound =>
  (seconds) =>
    first(seconds) + second(seconds)

function wave(sound: Sound, seconds = 10): Wave {
  const frames = seconds * RATE
  return {
    rate: RATE,
    channels: 1,
    frames,
    read: async (frame, count) => {
      expect(frame).toBeGreaterThanOrEqual(0)
      const length = Math.max(0, Math.min(count, frames - frame))
      return [Float32Array.from({ length }, (_, i) => sound((frame + i) / RATE))]
    },
  }
}

async function play(
  sounds: Sound[],
  { speed = 0.5 as 1 | 0.75 | 0.5, from = 0, pieces = 2, volumes = sounds.map(() => 1), length = 10 },
) {
  const read = openReader(
    sounds.map((sound) => wave(sound, length)),
    from * RATE,
    RATE,
    speed,
  )
  const played: number[][] = sounds.map(() => [])
  for (let piece = 0; piece < pieces; piece++) {
    const tracks = await read(volumes)
    tracks.forEach(([samples], track) => played[track].push(...samples))
  }
  return played
}

const rises = (samples: number[]) =>
  samples.filter((sample, i) => i > 0 && samples[i - 1] < 0 && sample >= 0).length

const biggestStep = (samples: number[]) =>
  samples.reduce((most, sample, i) => (i > 0 ? Math.max(most, Math.abs(sample - samples[i - 1])) : most), 0)

const furthestApart = (one: number[], other: number[]) =>
  one.reduce((most, sample, i) => Math.max(most, Math.abs(sample - other[i])), 0)

describe('openReader', () => {
  it('leaves the sound alone at normal speed', async () => {
    const sound = tone(440)

    const [samples] = await play([sound], { speed: 1, from: 3 })

    expect(samples).toHaveLength(2 * RATE)
    expect(furthestApart(samples, samples.map((_, i) => sound(3 + i / RATE)))).toBeLessThan(1e-6)
  })

  it.each([0.75, 0.5] as const)('keeps the pitch at %sx', async (speed) => {
    for (const hertz of [41, 440, 1319]) {
      const [samples] = await play([tone(hertz)], { speed })

      expect(samples).toHaveLength(2 * RATE)
      expect(Math.abs(rises(samples) / 2 / hertz - 1)).toBeLessThan(0.02)
    }
  })

  it.each([
    [0.75, 4 / 3],
    [0.5, 2],
  ] as const)('stretches the time at %sx', async (speed, expected) => {
    const late: Sound = (seconds) => (seconds < 1 ? 0 : tone(440)(seconds))

    const [samples] = await play([late], { speed, pieces: 3 })

    const heard = samples.findIndex((sample) => Math.abs(sample) > 0.1) / RATE
    expect(Math.abs(heard - expected)).toBeLessThan(0.04)
  })

  it('starts exactly where it is asked to', async () => {
    const sound = tone(440)

    const [samples] = await play([sound], { from: 2.5 })

    expect(samples[0]).toBeCloseTo(sound(2.5))
    expect(samples[100]).toBeCloseTo(sound(2.5 + 100 / RATE), 1)
  })

  it('has no clicks, also where two pieces meet', async () => {
    const [samples] = await play([tone(220)], { pieces: 4 })

    expect(biggestStep(samples)).toBeLessThan(1.2 * biggestStep(Array.from({ length: RATE }, (_, i) => tone(220)(i / RATE))))
  })

  it('moves every track in the same way', async () => {
    const [bass, guitar] = [tone(82), tone(330)]

    const [playedBass, playedGuitar] = await play([bass, guitar], {})
    const [together] = await play([both(bass, guitar)], {})

    expect(furthestApart(playedBass.map((sample, i) => sample + playedGuitar[i]), together)).toBeLessThan(1e-5)
  })

  it('listens only to the tracks that can be heard', async () => {
    const [bass, guitar] = [tone(82), tone(330)]

    const [, soloed] = await play([bass, guitar], { volumes: [0, 1] })
    const [alone] = await play([guitar], {})

    expect(furthestApart(soloed, alone)).toBeLessThan(1e-6)
  })

  it('goes on when nothing can be heard', async () => {
    const late: Sound = (seconds) => (seconds < 1 ? 0 : 0.5)

    const [samples] = await play([late], { volumes: [0], pieces: 3 })

    expect(samples.findIndex((sample) => sample > 0.1) / RATE).toBeCloseTo(2, 1)
  })

  it('is silent after the end of the song', async () => {
    const [samples] = await play([() => 0.5], { from: 0.5, length: 1, pieces: 2 })

    expect(samples).toHaveLength(2 * RATE)
    expect(samples[Math.round(0.9 * RATE)]).toBeCloseTo(0.5)
    expect(samples.slice(Math.round(1.1 * RATE)).every((sample) => sample === 0)).toBe(true)
  })
})
