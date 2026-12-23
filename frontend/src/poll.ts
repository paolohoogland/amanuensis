import { ConnectionError, isBusy, type Status } from './api'

type Options<T> = {
  intervalMs: number
  signal: AbortSignal
  onUpdate(job: T): void
  onLost(): void
  onError(message: string): void
}

const LONGEST_WAIT_MS = 10_000

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms))

export async function poll<T extends { status: Status }>(
  request: () => Promise<T>,
  refresh: (job: T) => Promise<T>,
  { intervalMs, signal, onUpdate, onLost, onError }: Options<T>,
): Promise<void> {
  let ask = request
  let wait = intervalMs
  while (!signal.aborted) {
    try {
      const job = await ask()
      if (signal.aborted) {
        return
      }
      onUpdate(job)
      if (!isBusy(job.status)) {
        return
      }
      ask = () => refresh(job)
      wait = intervalMs
    } catch (reason) {
      if (signal.aborted) {
        return
      }
      if (!(reason instanceof ConnectionError)) {
        onError((reason as Error).message)
        return
      }
      onLost()
      wait = Math.min(wait * 2, LONGEST_WAIT_MS)
    }
    await sleep(wait)
  }
}
