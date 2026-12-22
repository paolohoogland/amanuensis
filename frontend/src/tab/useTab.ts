import { useCallback, useEffect } from 'react'
import type { SeparationApi } from '../api'
import { usePolledJob } from '../usePolledJob'

export function useTab(
  api: SeparationApi,
  separationId: string,
  stem: string,
  pollIntervalMs: number,
) {
  const request = useCallback(() => api.getTab(separationId, stem), [api, separationId, stem])
  const { job: stemTab, error, start } = usePolledJob(request, pollIntervalMs)

  useEffect(() => {
    start(request)
  }, [start, request])

  return { stemTab, error: error ?? stemTab?.error ?? null }
}
