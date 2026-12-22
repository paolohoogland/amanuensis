import { useState } from 'react'
import type { Separation, SeparationApi } from './api'
import type { LoadPlayer } from './mixer/loadPlayer'
import { Mixer } from './mixer/Mixer'
import { PlayBar } from './mixer/PlayBar'
import { useMix } from './mixer/useMix'
import { usePlayer } from './mixer/usePlayer'
import { tabStems } from './stems'
import { StemSwitch } from './tab/StemSwitch'
import { TabView } from './tab/TabView'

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
  const { player, error } = usePlayer(loadPlayer, tracks)
  const [mix, setMix] = useMix(player, stems, background)
  const [mixing, setMixing] = useState(false)
  const choices = tabStems(stems)
  const [shown, setShown] = useState<string | undefined>(choices[0])

  return (
    <>
      <div className="song-bar">
        <PlayBar player={player} error={error} />
        {shown && <StemSwitch stems={choices} shown={shown} onShow={setShown} />}
        <button type="button" aria-expanded={mixing} onClick={() => setMixing(!mixing)}>
          Mixer
        </button>
        {mixing && <Mixer mix={mix} onChange={setMix} />}
      </div>
      <main>
        {shown ? (
          <TabView
            key={shown}
            api={api}
            separationId={id}
            stem={shown}
            player={player}
            pollIntervalMs={pollIntervalMs}
          />
        ) : (
          <p>This song has no guitar or bass</p>
        )}
      </main>
    </>
  )
}
