import { AlphaTabApi, NotationElement, PlayerMode, ScrollMode } from '@coderline/alphatab'
import { useEffect, useRef, useState } from 'react'
import './AlphaTab.css'
import type { Player } from '../mixer/player'
import { followPlayer } from './followPlayer'

const SETTINGS = {
  display: { resources: { barSeparatorColor: '#000000', barNumberColor: '#e04040' } },
  notation: { elements: new Map([[NotationElement.EffectDynamics, false]]) },
  player: {
    playerMode: PlayerMode.EnabledExternalMedia,
    enableSeekToClick: true,
    enablePlaybackRangeSelection: false,
    scrollMode: ScrollMode.Continuous,
    scrollElement: 'main',
    scrollOffsetY: -10,
  },
}

type Props = {
  tex: string
  player: Player | null
}

export function AlphaTab({ tex, player }: Props) {
  const sheet = useRef<HTMLDivElement>(null)
  const [tab, setTab] = useState<AlphaTabApi | null>(null)

  useEffect(() => {
    if (sheet.current === null) {
      return
    }
    const drawn = new AlphaTabApi(sheet.current, SETTINGS)
    drawn.tex(tex)
    setTab(drawn)
    return () => {
      setTab(null)
      drawn.destroy()
    }
  }, [tex])

  useEffect(() => {
    if (tab !== null && player !== null) {
      return followPlayer(tab, player)
    }
  }, [tab, player])

  return (
    <div className="tab-sheet">
      <div ref={sheet} />
    </div>
  )
}
