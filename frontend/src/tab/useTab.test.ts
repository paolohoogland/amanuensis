import { renderHook, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import type { StemTab, Tab } from '../api'
import { fakeApi } from '../test/fakeApi'
import { useTab } from './useTab'

const tab: Tab = { tuning: 'standard', strings: [], bars: [], unplayable: [] }

function stemTab(overrides: Partial<StemTab> = {}): StemTab {
  return { stem: 'bass', status: 'queued', error: null, tab: null, ...overrides }
}

function writingApi(...updates: StemTab[]) {
  return fakeApi({
    getTab: vi.fn().mockImplementation(() => Promise.resolve(updates.shift() ?? stemTab())),
  })
}

describe('useTab', () => {
  it('asks for the tab until it is written', async () => {
    const api = writingApi(
      stemTab(),
      stemTab({ status: 'running' }),
      stemTab({ status: 'done', tab }),
    )

    const { result } = renderHook(() => useTab(api, 'abc', 'bass', 0))

    await waitFor(() => expect(result.current.stemTab?.tab).toEqual(tab))
    expect(api.getTab).toHaveBeenCalledTimes(3)
    expect(api.getTab).toHaveBeenCalledWith('abc', 'bass')
  })

  it('says why a tab could not be written', async () => {
    const api = writingApi(stemTab({ status: 'failed', error: 'no beats today' }))

    const { result } = renderHook(() => useTab(api, 'abc', 'bass', 0))

    await waitFor(() => expect(result.current.error).toBe('no beats today'))
  })

  it('says when the request fails', async () => {
    const api = fakeApi({ getTab: vi.fn().mockRejectedValue(new Error('Request failed: 404')) })

    const { result } = renderHook(() => useTab(api, 'abc', 'bass', 0))

    await waitFor(() => expect(result.current.error).toBe('Request failed: 404'))
  })
})
