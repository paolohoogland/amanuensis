import { isBusy, type Status } from './api'

type Options<T> = {
  intervalMs: number
  signal: AbortSignal
  onUpdate(job: T): void
  onError(message: string): void
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms))

export async function poll<T extends { status: Status }>(
  request: () => Promise<T>,
  refresh: (job: T) => Promise<T>,
  { intervalMs, signal, onUpdate, onError }: Options<T>,
): Promise<void> {
  try {
    let job = await request()
    while (!signal.aborted) {
      onUpdate(job)
      if (!isBusy(job.status)) {
        return
      }
      await sleep(intervalMs)
      if (signal.aborted) {
        return
      }
      job = await refresh(job)
    }
  } catch (reason) {
    if (!signal.aborted) {
      onError((reason as Error).message)
    }
  }
}
