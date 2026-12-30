import { useState } from 'react'
import './Song.css'
import type { Separation, SeparationApi } from '../api/client'
import type { LoadPlayer } from '../mixer/loadPlayer'
import { Mixer } from '../mixer/Mixer'
import { PlayBar } from '../mixer/PlayBar'
import { useMix } from '../mixer/useMix'
import { usePlayer } from '../mixer/usePlayer'
import { ConnectionLost } from '../shared/ConnectionLost'
import { tabStems } from '../shared/stems'
import { FirstTab } from '../tab/FirstTab'
import { StemSwitch } from '../tab/StemSwitch'
import { TabView } from '../tab/TabView'
import { useTabs } from '../tab/useTabs'

type Props = {
  api: SeparationApi
  loadPlayer: LoadPlayer
  separation: Separation
  pollIntervalMs: number
}

export function Song({ api, loadPlayer, separation, pollIntervalMs }: Props) {
  const { id, stems, background } = separation
  const tracks = [...stems, background]
    .filter((name) => name !== null)
    .map((name) => ({ name, url: api.stemUrl(id, name) }))
  const { player, error, lost: stemsLost } = usePlayer(loadPlayer, tracks)
  const [mix, setMix] = useMix(player, stems, background)
  const [mixing, setMixing] = useState(false)
  const choices = tabStems(stems)
  const { tabs, lost: tabsLost, ask } = useTabs(api, id, choices, pollIntervalMs)
  const [chosen, setChosen] = useState<string | null>(null)
  const known = choices.every((stem) => tabs[stem] !== undefined)
  const started = choices.find((stem) => tabs[stem]?.status !== 'idle')
  const shown = chosen ?? (known ? started : undefined)
  const shownTab = shown && tabs[shown]

  function choose(stem: string) {
    if (tabs[stem]?.status === 'idle') {
      ask(stem)
      setChosen(shown ?? stem)
    } else {
      setChosen(stem)
    }
  }

  return (
    <>
      <div className="bar song-bar">
        <PlayBar player={player} error={error} />
        {shown && <StemSwitch stems={choices} tabs={tabs} shown={shown} onChoose={choose} />}
        <button type="button" aria-expanded={mixing} onClick={() => setMixing(!mixing)}>
          Mixer
        </button>
        {mixing && <Mixer mix={mix} onChange={setMix} />}
      </div>
      {(stemsLost || tabsLost) && <ConnectionLost />}
      <main>
        {choices.length === 0 && <p>This song has no guitar or bass</p>}
        {choices.length > 0 && known && !shown && <FirstTab stems={choices} onChoose={choose} />}
        {shownTab && <TabView key={shown} stemTab={shownTab} player={player} />}
      </main>
    </>
  )
}
