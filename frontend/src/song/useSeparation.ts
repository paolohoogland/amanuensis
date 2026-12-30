import { useCallback, useEffect, useRef, useState } from 'react'
import type { Separation, SeparationApi } from '../api/client'
import { poll } from '../api/poll'
import { readSeparationId, writeSeparationId } from './separationUrl'

export function useSeparation(api: SeparationApi, pollIntervalMs: number) {
  const [separation, setSeparation] = useState<Separation | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [lost, setLost] = useState(false)
  const current = useRef<AbortController | null>(null)

  const show = useCallback((shown: Separation | null, reason: string | null = null) => {
    setSeparation(shown)
    setError(reason)
    setLost(false)
  }, [])

  const restart = useCallback(() => {
    current.current?.abort()
    current.current = new AbortController()
    return current.current.signal
  }, [])

  const follow = useCallback(
    (request: () => Promise<Separation>, signal: AbortSignal) =>
      void poll<Separation>(request, ({ id }) => api.get(id), {
        intervalMs: pollIntervalMs,
        signal,
        onUpdate: show,
        onLost: () => setLost(true),
        onError: (reason) => show(null, reason),
      }),
    [api, pollIntervalMs, show],
  )

  useEffect(() => {
    const id = readSeparationId()
    if (id !== null) {
      follow(() => api.get(id), restart())
    }
    return () => current.current?.abort()
  }, [api, follow, restart])

  async function upload(file: File) {
    const signal = restart()
    show(null)
    try {
      const started = await api.upload(file)
      if (!signal.aborted) {
        writeSeparationId(started.id)
        follow(async () => started, signal)
      }
    } catch (reason) {
      if (!signal.aborted) {
        show(null, (reason as Error).message)
      }
    }
  }

  return { separation, error, lost, upload }
}
