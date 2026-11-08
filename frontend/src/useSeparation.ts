import { useCallback, useEffect } from 'react'
import type { Separation, SeparationApi } from './api'
import { readSeparationId, writeSeparationId } from './separationUrl'
import { usePolledJob } from './usePolledJob'

export function useSeparation(api: SeparationApi, pollIntervalMs: number) {
  const refresh = useCallback((separation: Separation) => api.get(separation.id), [api])
  const { job: separation, error, start } = usePolledJob(refresh, pollIntervalMs)

  useEffect(() => {
    const id = readSeparationId()
    if (id !== null) {
      start(() => api.get(id))
    }
  }, [api, start])

  function upload(file: File) {
    return start(async () => {
      const started = await api.upload(file)
      writeSeparationId(started.id)
      return started
    })
  }

  return { separation, error, upload }
}
