import { act, renderHook, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ConnectionError, type Separation, type Status } from '../api/client'
import { fakeApi } from '../test/fakeApi'
import { useSeparation } from './useSeparation'

const song = new File(['audio'], 'song.mp3')

const separation = (status: Status): Separation => ({
  id: 'abc',
  status,
  stems: [],
  background: null,
  error: null,
})

function setup() {
  const get = vi.fn(async () => separation('running'))
  const uploadSong = vi.fn(async () => separation('queued'))
  const api = fakeApi({ get, upload: uploadSong })
  const { result } = renderHook(() => useSeparation(api, 0))
  return { get, uploadSong, result }
}

describe('useSeparation', () => {
  beforeEach(() => window.history.replaceState(null, '', '/'))

  it('says when the connection is lost, and when it is back', async () => {
    const { get, result } = setup()
    get.mockRejectedValue(new ConnectionError())

    act(() => void result.current.upload(song))
    await waitFor(() => expect(result.current.lost).toBe(true))
    expect(result.current.separation?.status).toBe('queued')

    get.mockResolvedValue(separation('done'))
    await waitFor(() => expect(result.current.separation?.status).toBe('done'))
    expect(result.current.lost).toBe(false)
    expect(result.current.error).toBeNull()
  })

  it('never uploads a song twice by itself', async () => {
    const { uploadSong, result } = setup()
    uploadSong.mockRejectedValue(new ConnectionError())

    act(() => void result.current.upload(song))

    await waitFor(() => expect(result.current.error).toBe('Could not reach the server'))
    await new Promise((resolve) => setTimeout(resolve, 20))
    expect(uploadSong).toHaveBeenCalledOnce()
    expect(result.current.lost).toBe(false)
  })

  it('forgets a song that the server no longer knows', async () => {
    const { get, result } = setup()
    get.mockRejectedValueOnce(new ConnectionError()).mockRejectedValue(new Error('upload again'))

    act(() => void result.current.upload(song))

    await waitFor(() => expect(result.current.error).toBe('upload again'))
    expect(result.current.separation).toBeNull()
    expect(result.current.lost).toBe(false)
  })
})
