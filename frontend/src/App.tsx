import { Fragment, useState, type FormEvent } from 'react'
import { isFinished, type SeparationApi } from './api'
import type { LoadPlayer } from './mixer/loadPlayer'
import { Mixer } from './mixer/Mixer'
import { Tabs } from './tab/Tabs'
import { Transcriptions } from './transcription/Transcriptions'
import { useSeparation } from './useSeparation'

type Props = {
  api: SeparationApi
  loadPlayer: LoadPlayer
  pollIntervalMs?: number
}

export default function App({ api, loadPlayer, pollIntervalMs = 1000 }: Props) {
  const [file, setFile] = useState<File | null>(null)
  const { separation, error, upload } = useSeparation(api, pollIntervalMs)
  const busy = separation !== null && !isFinished(separation.status)

  function submit(event: FormEvent) {
    event.preventDefault()
    if (file) {
      upload(file)
    }
  }

  return (
    <main>
      <h1>Amanuensis</h1>
      <form onSubmit={submit}>
        <label>
          Song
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
      {separation && <p role="status">Status: {separation.status}</p>}
      {(error ?? separation?.error) && <p role="alert">{error ?? separation?.error}</p>}
      {separation?.status === 'done' && (
        <Fragment key={separation.id}>
          <Mixer
            loadPlayer={loadPlayer}
            tracks={separation.stems.map((stem) => ({
              name: stem,
              url: api.stemUrl(separation.id, stem),
            }))}
            background={
              separation.background ? api.stemUrl(separation.id, separation.background) : undefined
            }
          />
          <Tabs
            api={api}
            separationId={separation.id}
            stems={separation.stems}
            pollIntervalMs={pollIntervalMs}
          />
          <Transcriptions
            api={api}
            separationId={separation.id}
            stems={separation.stems}
            pollIntervalMs={pollIntervalMs}
          />
        </Fragment>
      )}
    </main>
  )
}
