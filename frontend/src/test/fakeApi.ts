import { vi } from 'vitest'
import type { SeparationApi } from '../api'

export function fakeApi(overrides: Partial<SeparationApi> = {}): SeparationApi {
  return {
    upload: vi.fn(),
    get: vi.fn(),
    stemUrl: (id, stem) => `/separations/${id}/stems/${stem}`,
    transcribe: vi.fn(),
    getTranscription: vi.fn(),
    midiUrl: (id, stem) => `/separations/${id}/transcriptions/${stem}/midi`,
    getTab: vi.fn((_, stem) =>
      Promise.resolve({ stem, status: 'queued' as const, error: null, tab: null }),
    ),
    ...overrides,
  }
}
