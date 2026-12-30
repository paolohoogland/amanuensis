export type Status = 'idle' | 'queued' | 'running' | 'done' | 'failed'

export type Separation = {
  id: string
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
  upload(file: File): Promise<Separation>
  get(id: string): Promise<Separation>
  stemUrl(id: string, stem: string): string
  getTab(id: string, stem: string): Promise<StemTab>
  askTab(id: string, stem: string): Promise<StemTab>
}

export function isBusy(status: Status): boolean {
  return status === 'queued' || status === 'running'
}

export class ConnectionError extends Error {
  constructor() {
    super('Could not reach the server')
  }
}

const UNREACHABLE = [502, 503, 504]

async function receive<T>(answer: Promise<T>): Promise<T> {
  try {
    return await answer
  } catch {
    throw new ConnectionError()
  }
}

export async function read<T>(
  response: Promise<Response>,
  body: (response: Response) => Promise<T>,
): Promise<T> {
  const resolved = await receive(response)
  if (UNREACHABLE.includes(resolved.status)) {
    throw new ConnectionError()
  }
  if (resolved.status === 404) {
    throw new Error('This song is no longer on the server. Please upload it again.')
  }
  if (!resolved.ok) {
    throw new Error(`Request failed: ${resolved.status}`)
  }
  return receive(body(resolved))
}

function json<T>(response: Promise<Response>): Promise<T> {
  return read(response, (resolved) => resolved.json())
}

export function createHttpApi(fetcher: typeof fetch = fetch): SeparationApi {
  const tabUrl = (id: string, stem: string) => `/separations/${id}/tabs/${stem}`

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
    getTab(id, stem) {
      return json(fetcher(tabUrl(id, stem)))
    },
    askTab(id, stem) {
      return json(fetcher(tabUrl(id, stem), { method: 'POST' }))
    },
  }
}
