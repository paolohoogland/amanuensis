import { ConnectionError } from './client'

type Options = {
  waitMs: number
  signal: AbortSignal
  onLost(): void
}

const LONGEST_WAIT_MS = 10_000

export const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms))

export async function retry<T>(
  request: () => Promise<T>,
  { waitMs, signal, onLost }: Options,
): Promise<T> {
  let wait = waitMs
  while (true) {
    try {
      return await request()
    } catch (reason) {
      if (signal.aborted || !(reason instanceof ConnectionError)) {
        throw reason
      }
    }
    onLost()
    wait = Math.min(wait * 2, LONGEST_WAIT_MS)
    await sleep(wait)
    signal.throwIfAborted()
  }
}
