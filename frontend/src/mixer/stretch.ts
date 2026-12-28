import type { Speed } from './speed'
import type { Wave } from './wave'

type Samples = Float32Array<ArrayBuffer>

export type Reader = (volumes: number[]) => Promise<Samples[][]>

const HOPS = 100
const REACH_IN_HOPS = 1.2
const COARSE_STEP = 4

export function openReader(waves: Wave[], from: number, count: number, speed: Speed): Reader {
  return speed === 1 ? readPlain(waves, from, count) : readSlowly(waves, from, count, speed)
}

function readPlain(waves: Wave[], from: number, count: number): Reader {
  let frame = from
  return () => {
    const start = frame
    frame += count
    return Promise.all(waves.map((wave) => wave.read(start, count)))
  }
}

function readSlowly(waves: Wave[], from: number, count: number, speed: Speed): Reader {
  const hop = count / HOPS
  const reach = Math.round(hop * REACH_IN_HOPS)
  const margin = reach + COARSE_STEP
  const fade = Float32Array.from({ length: hop }, (_, i) => (1 - Math.cos((Math.PI * i) / hop)) / 2)
  let hopsDone = 0
  let tail = from

  return async (volumes) => {
    const places = Array.from(
      { length: HOPS },
      (_, index) => from + Math.round((hopsDone + index) * hop * speed),
    )
    hopsDone += HOPS
    const start = places[0] - margin
    const length = places[HOPS - 1] + margin + 2 * hop - start
    const inputs = await Promise.all(waves.map((wave) => readPadded(wave, start, length)))
    const guide = mixDown(inputs, volumes, length)
    const joins = places.map((place) => {
      const leave = tail - start
      const enter = findAlike(guide, leave, place - start, hop, reach)
      tail = start + enter + hop
      return { leave, enter }
    })
    return inputs.map((channels) => channels.map((input) => crossfade(input, joins, fade)))
  }
}

async function readPadded(wave: Wave, start: number, length: number): Promise<Samples[]> {
  const missing = Math.max(0, -start)
  const channels = await wave.read(start + missing, length - missing)
  return channels.map((samples) => {
    const padded = new Float32Array(length)
    padded.set(samples, missing)
    return padded
  })
}

function mixDown(tracks: Samples[][], volumes: number[], length: number): Samples {
  const mix = new Float32Array(length)
  tracks.forEach((channels, track) => {
    const volume = volumes[track]
    if (volume > 0) {
      channels.forEach((samples) => {
        for (let i = 0; i < length; i++) {
          mix[i] += volume * samples[i]
        }
      })
    }
  })
  return mix
}

function findAlike(
  guide: Samples,
  wanted: number,
  place: number,
  length: number,
  reach: number,
): number {
  const search = (middle: number, distance: number, step: number) => {
    let best = middle
    let highest = likeness(guide, wanted, middle, length, step)
    for (let at = middle - distance; at <= middle + distance; at += step) {
      const score = likeness(guide, wanted, at, length, step)
      if (score > highest) {
        highest = score
        best = at
      }
    }
    return best
  }
  return search(search(place, reach, COARSE_STEP), COARSE_STEP, 1)
}

function likeness(
  guide: Samples,
  one: number,
  other: number,
  length: number,
  step: number,
): number {
  let product = 0
  let energy = 0
  for (let i = 0; i < length; i += step) {
    product += guide[one + i] * guide[other + i]
    energy += guide[other + i] ** 2
  }
  return energy === 0 ? 0 : product / Math.sqrt(energy)
}

function crossfade(
  input: Samples,
  joins: { leave: number; enter: number }[],
  fade: Float32Array,
): Samples {
  const hop = fade.length
  const output = new Float32Array(joins.length * hop)
  joins.forEach(({ leave, enter }, index) => {
    for (let i = 0; i < hop; i++) {
      output[index * hop + i] = input[leave + i] * (1 - fade[i]) + input[enter + i] * fade[i]
    }
  })
  return output
}
