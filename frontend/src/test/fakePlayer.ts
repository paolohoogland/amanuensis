import { vi } from 'vitest'
import type { LoadPlayer } from '../mixer/loadPlayer'
import type { Player } from '../mixer/player'
import type { Speed } from '../mixer/speed'

export function fakePlayer(duration = 120) {
  const volumes: Record<string, number> = {}
  let position = 0
  let playing = false
  let speed: Speed = 1
  const player = {
    duration,
    play: vi.fn(async () => {
      playing = true
    }),
    pause: vi.fn(() => {
      playing = false
    }),
    playing: () => playing,
    seek: vi.fn(async (time: number) => {
      position = time
    }),
    position: () => position,
    speed: () => speed,
    setSpeed: vi.fn(async (value: Speed) => {
      speed = value
    }),
    setVolume: (track: string, volume: number) => {
      volumes[track] = volume
    },
    close: vi.fn(),
  } satisfies Player
  return {
    player,
    volumes,
    load: vi.fn<LoadPlayer>(async () => player),
    moveTo: (time: number) => {
      position = time
    },
  }
}
