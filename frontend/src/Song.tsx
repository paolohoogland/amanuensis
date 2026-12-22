import { useState } from 'react'
import type { Separation, SeparationApi } from './api'
import type { LoadPlayer } from './mixer/loadPlayer'
import { Mixer } from './mixer/Mixer'
import { PlayBar } from './mixer/PlayBar'
import { useMix } from './mixer/useMix'
import { usePlayer } from './mixer/usePlayer'
import { instrumentOf, tabStems } from './stems'
import { StemSwitch } from './tab/StemSwitch'
import { TabView } from './tab/TabView'
import { useTabs } from './tab/useTabs'

type Props = {
  api: SeparationApi
  loadPlayer: LoadPlayer
  separation: Separation
  pollIntervalMs: number
}

export function Song({ api, loadPlayer, separation, pollIntervalMs }: Props) {
  const { id, stems, background, wanted } = separation
  const tracks = [...stems, background]
    .filter((name) => name !== null)
    .map((name) => ({ name, url: api.stemUrl(id, name) }))
  const { player, error } = usePlayer(loadPlayer, tracks)
  const [mix, setMix] = useMix(player, stems, background)
  const [mixing, setMixing] = useState(false)
  const choices = tabStems(stems)
  const { tabs, ask } = useTabs(api, id, choices, pollIntervalMs)
  const [shown, setShown] = useState<string | undefined>(
    choices.find((stem) => instrumentOf(stem) === wanted) ?? choices[0],
  )
  const shownTab = shown && tabs[shown]

  function choose(stem: string) {
    const unasked = tabs[stem]?.status === 'idle'
    if (unasked) {
      ask(stem)
    }
    if (!unasked || (shownTab && shownTab.status === 'idle')) {
      setShown(stem)
    }
  }

  return (
    <>
      <div className="song-bar">
        <PlayBar player={player} error={error} />
        {shown && <StemSwitch stems={choices} tabs={tabs} shown={shown} onChoose={choose} />}
        <button type="button" aria-expanded={mixing} onClick={() => setMixing(!mixing)}>
          Mixer
        </button>
        {mixing && <Mixer mix={mix} onChange={setMix} />}
      </div>
      <main>
        {!shown && <p>This song has no guitar or bass</p>}
        {shownTab && <TabView key={shown} stemTab={shownTab} player={player} />}
      </main>
    </>
  )
}
