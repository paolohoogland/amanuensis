export type Status = 'queued' | 'running' | 'done' | 'failed'

export type Separation = {
  id: string
  status: Status
  stems: string[]
  background: string | null
  error: string | null
}

export type TranscribedNote = {
  start: number
  end: number
  pitch: number
  name: string
  amplitude: number
}

export type Transcription = {
  stem: string
  status: Status
  notes: TranscribedNote[]
  error: string | null
}

export type TabNote = {
  string: number
  fret: number
}

export type TabEvent = {
  slots: 16 | 12 | 8 | 6 | 4 | 3 | 2 | 1
  tied: boolean
  notes: TabNote[]
}

export type TabBar = {
  start: number
  beats: number
  tempo: number
  events: TabEvent[]
}

export type Tab = {
  tuning: 'standard' | 'drop-d'
  strings: string[]
  bars: TabBar[]
  unplayable: { start: number; name: string }[]
}

export type StemTab = {
  stem: string
  status: Status
  error: string | null
  tab: Tab | null
}

export type SeparationApi = {
  upload(file: File): Promise<Separation>
  get(id: string): Promise<Separation>
  stemUrl(id: string, stem: string): string
  transcribe(id: string, stem: string): Promise<Transcription>
  getTranscription(id: string, stem: string): Promise<Transcription>
  midiUrl(id: string, stem: string): string
  getTab(id: string, stem: string): Promise<StemTab>
}

export function isFinished(status: Status): boolean {
  return status === 'done' || status === 'failed'
}

export function createHttpApi(fetcher: typeof fetch = fetch): SeparationApi {
  async function json<T>(response: Promise<Response>): Promise<T> {
    const resolved = await response
    if (!resolved.ok) {
      throw new Error(`Request failed: ${resolved.status}`)
    }
    return resolved.json()
  }

  const transcriptionUrl = (id: string, stem: string) => `/separations/${id}/transcriptions/${stem}`

  return {
    upload(file) {
      const body = new FormData()
      body.append('file', file)
      return json(fetcher('/separations', { method: 'POST', body }))
    },
    get(id) {
      return json(fetcher(`/separations/${id}`))
    },
    stemUrl(id, stem) {
      return `/separations/${id}/stems/${stem}`
    },
    transcribe(id, stem) {
      return json(fetcher(transcriptionUrl(id, stem), { method: 'POST' }))
    },
    getTranscription(id, stem) {
      return json(fetcher(transcriptionUrl(id, stem)))
    },
    midiUrl(id, stem) {
      return `${transcriptionUrl(id, stem)}/midi`
    },
    getTab(id, stem) {
      return json(fetcher(`/separations/${id}/tabs/${stem}`))
    },
  }
}
