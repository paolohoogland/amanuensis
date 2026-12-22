import { vi } from 'vitest'
import type { SeparationApi } from '../api'

export function fakeApi(overrides: Partial<SeparationApi> = {}): SeparationApi {
  return {
    upload: vi.fn(),
    get: vi.fn(),
    stemUrl: (id, stem) => `/separations/${id}/stems/${stem}`,
    getTab: vi.fn((_, stem) =>
      Promise.resolve({ stem, status: 'queued' as const, error: null, tab: null }),
    ),
    ...overrides,
  }
}
