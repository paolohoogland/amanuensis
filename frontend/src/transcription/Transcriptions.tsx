import { useCallback } from 'react'
import { isFinished, type SeparationApi, type Transcription } from '../api'
import { isTranscribable, stemLabel } from '../stems'
import { usePolledJob } from '../usePolledJob'

type Props = {
  api: SeparationApi
  separationId: string
  stems: string[]
  pollIntervalMs: number
}

export function Transcriptions({ api, separationId, stems, pollIntervalMs }: Props) {
  const transcribable = stems.filter(isTranscribable)
  if (transcribable.length === 0) {
    return null
  }
  return (
    <section aria-label="Transcriptions">
      <h2>Transcriptions</h2>
      <ul>
        {transcribable.map((stem) => (
          <TranscriptionRow
            key={stem}
            api={api}
            separationId={separationId}
            stem={stem}
            pollIntervalMs={pollIntervalMs}
          />
        ))}
      </ul>
    </section>
  )
}

type RowProps = Omit<Props, 'stems'> & { stem: string }

function TranscriptionRow({ api, separationId, stem, pollIntervalMs }: RowProps) {
  const refresh = useCallback(
    (transcription: Transcription) => api.getTranscription(separationId, transcription.stem),
    [api, separationId],
  )
  const { job, error, start } = usePolledJob(refresh, pollIntervalMs)
  const label = stemLabel(stem)
  const busy = job !== null && !isFinished(job.status)
  const problem = error ?? job?.error

  return (
    <li aria-label={`${label} transcription`}>
      <button
        type="button"
        disabled={busy}
        onClick={() => start(() => api.transcribe(separationId, stem))}
      >
        Transcribe {label}
      </button>
      {job && <span role="status">{job.status}</span>}
      {job?.status === 'done' && (
        <>
          <span>{job.notes.length} notes</span>
          <a href={api.midiUrl(separationId, stem)} download={`${stem}.mid`}>
            Download {label} MIDI
          </a>
        </>
      )}
      {problem && <span role="alert">{problem}</span>}
    </li>
  )
}
