import { vi } from 'vitest'
import type { SeparationApi, StemTab } from '../api/client'

const queued = async (_: string, stem: string): Promise<StemTab> => ({
  stem,
  status: 'queued',
  error: null,
  tab: null,
})

export function fakeApi(overrides: Partial<SeparationApi> = {}): SeparationApi {
  return {
    upload: vi.fn(),
    get: vi.fn(),
    stemUrl: (id, stem) => `/separations/${id}/stems/${stem}`,
    getTab: vi.fn(queued),
    askTab: vi.fn(queued),
    ...overrides,
  }
}
