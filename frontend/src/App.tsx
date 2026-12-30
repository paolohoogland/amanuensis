import { useRef, useState, type FormEvent } from 'react'
import './App.css'
import { isBusy, type SeparationApi } from './api/client'
import type { LoadPlayer } from './mixer/loadPlayer'
import { ConnectionLost } from './shared/ConnectionLost'
import { Song } from './song/Song'
import { useSeparation } from './song/useSeparation'
import { toggleTheme } from './theme'

type Props = {
  api: SeparationApi
  loadPlayer: LoadPlayer
  pollIntervalMs?: number
}

export default function App({ api, loadPlayer, pollIntervalMs = 1000 }: Props) {
  const [file, setFile] = useState<File | null>(null)
  const form = useRef<HTMLFormElement>(null)
  const { separation, error, lost, upload } = useSeparation(api, pollIntervalMs)
  const busy = separation !== null && isBusy(separation.status)

  function submit(event: FormEvent) {
    event.preventDefault()
    if (file) {
      void upload(file)
      setFile(null)
      form.current?.reset()
    }
  }

  return (
    <>
      <header className="bar">
        <h1>Amanuensis</h1>
        <form ref={form} onSubmit={submit}>
          <label>
            Song{' '}
            <input
              type="file"
              accept="audio/*"
              onChange={(event) => setFile(event.target.files?.[0] ?? null)}
            />
          </label>
          <button type="submit" disabled={!file || busy}>
            Separate
          </button>
        </form>
        {separation && separation.status !== 'done' && (
          <p role="status">Status: {separation.status}</p>
        )}
        {(error ?? separation?.error) && <p role="alert">{error ?? separation?.error}</p>}
        <button type="button" className="theme" onClick={toggleTheme}>
          Light / dark
        </button>
      </header>
      {lost && <ConnectionLost />}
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
