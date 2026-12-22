import { useCallback, useEffect, useRef, useState } from 'react'
import type { SeparationApi, StemTab } from '../api'
import { poll } from '../poll'

export type Tabs = Partial<Record<string, StemTab>>

export function useTabs(
  api: SeparationApi,
  separationId: string,
  stems: string[],
  pollIntervalMs: number,
) {
  const [followed] = useState(stems)
  const [tabs, setTabs] = useState<Tabs>({})
  const current = useRef<AbortController | null>(null)

  const update = useCallback(
    (tab: StemTab) => setTabs((known) => ({ ...known, [tab.stem]: tab })),
    [],
  )

  const follow = useCallback(
    (stem: string, request: () => Promise<StemTab>, signal: AbortSignal) =>
      void poll(request, () => api.getTab(separationId, stem), {
        intervalMs: pollIntervalMs,
        signal,
        onUpdate: update,
        onError: (error) => update({ stem, status: 'failed', error, tab: null }),
      }),
    [api, separationId, pollIntervalMs, update],
  )

  useEffect(() => {
    const controller = new AbortController()
    current.current = controller
    followed.forEach((stem) =>
      follow(stem, () => api.getTab(separationId, stem), controller.signal),
    )
    return () => controller.abort()
  }, [api, separationId, followed, follow])

  function ask(stem: string) {
    if (current.current !== null) {
      update({ stem, status: 'queued', error: null, tab: null })
      follow(stem, () => api.askTab(separationId, stem), current.current.signal)
    }
  }

  return { tabs, ask }
}
