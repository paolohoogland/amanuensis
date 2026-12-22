import { useCallback, useEffect, useRef, useState } from 'react'
import type { Instrument, Separation, SeparationApi } from './api'
import { poll } from './poll'
import { readSeparationId, writeSeparationId } from './separationUrl'

export function useSeparation(api: SeparationApi, pollIntervalMs: number) {
  const [separation, setSeparation] = useState<Separation | null>(null)
  const [error, setError] = useState<string | null>(null)
  const current = useRef<AbortController | null>(null)

  const follow = useCallback(
    (request: () => Promise<Separation>) => {
      current.current?.abort()
      const controller = new AbortController()
      current.current = controller
      void poll<Separation>(request, ({ id }) => api.get(id), {
        intervalMs: pollIntervalMs,
        signal: controller.signal,
        onUpdate: setSeparation,
        onError: setError,
      })
    },
    [api, pollIntervalMs],
  )

  useEffect(() => {
    const id = readSeparationId()
    if (id !== null) {
      follow(() => api.get(id))
    }
    return () => current.current?.abort()
  }, [api, follow])

  function upload(file: File, wanted: Instrument) {
    setError(null)
    setSeparation(null)
    follow(async () => {
      const started = await api.upload(file, wanted)
      writeSeparationId(started.id)
      return started
    })
  }

  return { separation, error, upload }
}
