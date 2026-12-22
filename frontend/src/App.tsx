import { useRef, useState } from 'react'
import { isBusy, type Instrument, type SeparationApi } from './api'
import type { LoadPlayer } from './mixer/loadPlayer'
import { Song } from './Song'
import { useSeparation } from './useSeparation'

const INSTRUMENTS: Record<Instrument, string> = { guitar: 'Guitar', bass: 'Bass' }

type Props = {
  api: SeparationApi
  loadPlayer: LoadPlayer
  pollIntervalMs?: number
}

export default function App({ api, loadPlayer, pollIntervalMs = 1000 }: Props) {
  const [file, setFile] = useState<File | null>(null)
  const input = useRef<HTMLInputElement>(null)
  const { separation, error, upload } = useSeparation(api, pollIntervalMs)
  const busy = separation !== null && isBusy(separation.status)

  function separate(song: File, wanted: Instrument) {
    upload(song, wanted)
    setFile(null)
    if (input.current) {
      input.current.value = ''
    }
  }

  return (
    <>
      <header>
        <h1>Amanuensis</h1>
        <label>
          Song{' '}
          <input
            ref={input}
            type="file"
            accept="audio/*"
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          />
        </label>
        {file && (
          <div role="group" aria-label="Which tab first?" className="first-tab">
            Which tab first?
            {Object.entries(INSTRUMENTS).map(([instrument, label]) => (
              <button
                key={instrument}
                type="button"
                disabled={busy}
                onClick={() => separate(file, instrument as Instrument)}
              >
                {label}
              </button>
            ))}
          </div>
        )}
        {separation && separation.status !== 'done' && (
          <p role="status">Status: {separation.status}</p>
        )}
        {(error ?? separation?.error) && <p role="alert">{error ?? separation?.error}</p>}
      </header>
      {separation?.status === 'done' && (
        <Song
          key={separation.id}
          api={api}
          loadPlayer={loadPlayer}
          separation={separation}
          pollIntervalMs={pollIntervalMs}
        />
      )}
    </>
  )
}
