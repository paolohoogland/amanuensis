import { useEffect, useState } from 'react'
import type { LoadPlayer, Track } from './loadPlayer'
import type { Player } from './player'

export function usePlayer(loadPlayer: LoadPlayer, tracks: Track[]) {
  const [sources] = useState(tracks)
  const [player, setPlayer] = useState<Player | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    let loaded: Player | null = null
    loadPlayer(sources, signal).then(
      (ready) => {
        if (signal.aborted) {
          ready.close()
          return
        }
        loaded = ready
        setPlayer(ready)
      },
      (reason: Error) => {
        if (!signal.aborted) {
          setError(reason.message)
        }
      },
    )
    return () => {
      controller.abort()
      loaded?.close()
      setPlayer(null)
    }
  }, [loadPlayer, sources])

  return { player, error }
}
