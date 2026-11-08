import { useCallback, useEffect, useState } from 'react'
import { isFinished, type Status } from './api'

type Job = { status: Status }

export function usePolledJob<T extends Job>(
  refresh: (job: T) => Promise<T>,
  pollIntervalMs: number,
) {
  const [job, setJob] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (job === null || isFinished(job.status)) {
      return
    }
    const timer = setTimeout(() => {
      refresh(job).then(setJob, (reason: Error) => setError(reason.message))
    }, pollIntervalMs)
    return () => clearTimeout(timer)
  }, [job, refresh, pollIntervalMs])

  const start = useCallback(async (request: () => Promise<T>) => {
    setError(null)
    setJob(null)
    try {
      setJob(await request())
    } catch (reason) {
      setError((reason as Error).message)
    }
  }, [])

  return { job, error, start }
}
