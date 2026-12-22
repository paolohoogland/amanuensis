export type Status = 'idle' | 'queued' | 'running' | 'done' | 'failed'

export type Instrument = 'guitar' | 'bass'

export type Separation = {
  id: string
  wanted: Instrument
  status: Status
  stems: string[]
  background: string | null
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
  upload(file: File, wanted: Instrument): Promise<Separation>
  get(id: string): Promise<Separation>
  stemUrl(id: string, stem: string): string
  getTab(id: string, stem: string): Promise<StemTab>
  askTab(id: string, stem: string): Promise<StemTab>
}

export function isBusy(status: Status): boolean {
  return status === 'queued' || status === 'running'
}

export function createHttpApi(fetcher: typeof fetch = fetch): SeparationApi {
  async function json<T>(response: Promise<Response>): Promise<T> {
    const resolved = await response
    if (!resolved.ok) {
      throw new Error(`Request failed: ${resolved.status}`)
    }
    return resolved.json()
  }

  const tabUrl = (id: string, stem: string) => `/separations/${id}/tabs/${stem}`

  return {
    upload(file, wanted) {
      const body = new FormData()
      body.append('file', file)
      body.append('wanted', wanted)
      return json(fetcher('/separations', { method: 'POST', body }))
    },
    get(id) {
      return json(fetcher(`/separations/${id}`))
    },
    stemUrl(id, stem) {
      return `/separations/${id}/stems/${stem}`
    },
    getTab(id, stem) {
      return json(fetcher(tabUrl(id, stem)))
    },
    askTab(id, stem) {
      return json(fetcher(tabUrl(id, stem), { method: 'POST' }))
    },
  }
}
