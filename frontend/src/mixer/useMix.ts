import { useEffect, useState } from 'react'
import { anySoloed, createMix, isAudible } from './mix'
import type { Player } from './player'

export function useMix(player: Player | null, stems: string[], background: string | null) {
  const [mix, setMix] = useState(() => createMix(stems))

  useEffect(() => {
    if (player === null) {
      return
    }
    for (const [stem, { volume }] of Object.entries(mix)) {
      player.setVolume(stem, isAudible(mix, stem) ? volume : 0)
    }
    if (background !== null) {
      player.setVolume(background, anySoloed(mix) ? 0 : 1)
    }
  }, [player, mix, background])

  return [mix, setMix] as const
}
