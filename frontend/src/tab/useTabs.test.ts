import { act, renderHook, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { ConnectionError, type Status, type StemTab } from '../api/client'
import { fakeApi } from '../test/fakeApi'
import { useTabs } from './useTabs'

const stemTab = (stem: string, status: Status): StemTab => ({ stem, status, error: null, tab: null })

function setup(updates: Record<string, Status[]>) {
  const api = fakeApi({
    getTab: vi.fn(async (_, stem: string) => {
      const left = updates[stem]
      return stemTab(stem, left.length > 1 ? left.shift()! : left[0])
    }),
    askTab: vi.fn(async (_, stem: string) => stemTab(stem, 'queued')),
  })
  const { result, unmount } = renderHook(() => useTabs(api, 'abc', Object.keys(updates), 0))
  const statuses = () =>
    Object.fromEntries(Object.entries(result.current.tabs).map(([stem, tab]) => [stem, tab?.status]))
  return { api, result, statuses, unmount }
}

describe('useTabs', () => {
  it('follows every tab until it is written', async () => {
    const { api, statuses } = setup({ guitar_1: ['queued', 'running', 'done'], bass: ['idle'] })

    await waitFor(() => expect(statuses()).toEqual({ guitar_1: 'done', bass: 'idle' }))
    expect(vi.mocked(api.getTab).mock.calls.filter(([, stem]) => stem === 'bass')).toHaveLength(1)
    expect(api.askTab).not.toHaveBeenCalled()
  })

  it('asks for another tab and follows it, without touching the first', async () => {
    const { api, result, statuses } = setup({ guitar_1: ['done'], bass: ['idle', 'running', 'done'] })
    await waitFor(() => expect(statuses()).toEqual({ guitar_1: 'done', bass: 'idle' }))
    const first = result.current.tabs.guitar_1
    expect(first).toBeDefined()

    act(() => result.current.ask('bass'))
    expect(statuses().bass).toBe('queued')

    await waitFor(() => expect(statuses().bass).toBe('done'))
    expect(api.askTab).toHaveBeenCalledExactlyOnceWith('abc', 'bass')
    expect(result.current.tabs.guitar_1).toBe(first)
  })

  it('says why a tab could not be asked for', async () => {
    const { api, result, statuses } = setup({ bass: ['idle'] })
    vi.mocked(api.askTab).mockRejectedValue(new Error('Request failed: 404'))
    await waitFor(() => expect(statuses()).toEqual({ bass: 'idle' }))

    act(() => result.current.ask('bass'))

    await waitFor(() =>
      expect(result.current.tabs.bass).toMatchObject({
        status: 'failed',
        error: 'Request failed: 404',
      }),
    )
  })

  it('says when the connection is lost, and when every tab is back', async () => {
    const { api, result, statuses } = setup({ guitar_1: ['done'], bass: ['running'] })
    await waitFor(() => expect(statuses()).toEqual({ guitar_1: 'done', bass: 'running' }))
    expect(result.current.lost).toBe(false)

    vi.mocked(api.getTab).mockRejectedValue(new ConnectionError())
    await waitFor(() => expect(result.current.lost).toBe(true))
    expect(statuses()).toEqual({ guitar_1: 'done', bass: 'running' })

    vi.mocked(api.getTab).mockResolvedValue(stemTab('bass', 'done'))
    await waitFor(() => expect(statuses().bass).toBe('done'))
    expect(result.current.lost).toBe(false)
  })

  it('stops saying so when a tab turns out to be gone', async () => {
    const { api, result, statuses } = setup({ bass: ['running'] })
    vi.mocked(api.getTab)
      .mockRejectedValueOnce(new ConnectionError())
      .mockRejectedValue(new Error('upload again'))

    await waitFor(() => expect(statuses()).toEqual({ bass: 'failed' }))
    expect(result.current.tabs.bass?.error).toBe('upload again')
    expect(result.current.lost).toBe(false)
  })

  it('stops asking when the song goes away', async () => {
    const { api, statuses, unmount } = setup({ bass: ['queued'] })
    await waitFor(() => expect(statuses()).toEqual({ bass: 'queued' }))

    unmount()
    await new Promise((resolve) => setTimeout(resolve, 5))
    const calls = vi.mocked(api.getTab).mock.calls.length
    await new Promise((resolve) => setTimeout(resolve, 20))

    expect(api.getTab).toHaveBeenCalledTimes(calls)
  })
})
