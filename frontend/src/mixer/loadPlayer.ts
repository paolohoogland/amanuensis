import { createPlayer, type Player } from './player'
import { openWave } from './wave'

export type Track = {
  name: string
  url: string
}

export type LoadPlayer = (tracks: Track[], signal: AbortSignal) => Promise<Player>

const DOWNLOADS = 3

export function createLoadPlayer(fetcher: typeof fetch = fetch): LoadPlayer {
  return async (tracks, signal) => {
    const loaded = await mapLimited(tracks, DOWNLOADS, async ({ name, url }) => {
      const response = await fetcher(url, { signal })
      if (!response.ok) {
        throw new Error(`Could not load ${name}: ${response.status}`)
      }
      return { name, wave: await openWave(await response.blob()) }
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
