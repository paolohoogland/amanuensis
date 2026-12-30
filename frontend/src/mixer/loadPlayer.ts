import { read } from '../api/client'
import { retry } from '../api/retry'
import { createPlayer, type Player } from './player'
import { openWave } from './wave'

export type Track = {
  name: string
  url: string
}

export type LoadPlayer = (
  tracks: Track[],
  signal: AbortSignal,
  onLost: (lost: boolean) => void,
) => Promise<Player>

const DOWNLOADS = 3

export function createLoadPlayer(fetcher: typeof fetch = fetch, waitMs = 1000): LoadPlayer {
  return async (tracks, signal, onLost) => {
    const waiting = new Set<string>()
    const loaded = await mapLimited(tracks, DOWNLOADS, async ({ name, url }) => {
      const file = await retry(
        () => read(fetcher(url, { signal }), (response) => response.blob()),
        {
          waitMs,
          signal,
          onLost() {
            waiting.add(name)
            onLost(true)
          },
        },
      )
      waiting.delete(name)
      onLost(waiting.size > 0)
      return { name, wave: await openWave(file) }
    })
    return createPlayer(new AudioContext({ sampleRate: loaded[0].wave.rate }), loaded)
  }
}

async function mapLimited<T, R>(
  items: T[],
  limit: number,
  work: (item: T) => Promise<R>,
): Promise<R[]> {
  const results: R[] = []
  let next = 0
  async function takeNext(): Promise<void> {
    if (next < items.length) {
      const index = next++
      results[index] = await work(items[index])
      return takeNext()
    }
  }
  await Promise.all(Array.from({ length: limit }, takeNext))
  return results
}
