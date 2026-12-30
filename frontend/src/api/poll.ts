import { isBusy, type Status } from './client'
import { retry, sleep } from './retry'

type Options<T> = {
  intervalMs: number
  signal: AbortSignal
  onUpdate(job: T): void
  onLost(): void
  onError(message: string): void
}

export async function poll<T extends { status: Status }>(
  request: () => Promise<T>,
  refresh: (job: T) => Promise<T>,
  { intervalMs, signal, onUpdate, onLost, onError }: Options<T>,
): Promise<void> {
  const retrying = { waitMs: intervalMs, signal, onLost }
  try {
    let job = await retry(request, retrying)
    while (!signal.aborted) {
      onUpdate(job)
      if (!isBusy(job.status)) {
        return
      }
      await sleep(intervalMs)
      if (signal.aborted) {
        return
      }
      const last = job
      job = await retry(() => refresh(last), retrying)
    }
  } catch (reason) {
    if (!signal.aborted) {
      onError((reason as Error).message)
    }
  }
}
