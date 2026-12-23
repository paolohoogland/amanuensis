import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createLoadPlayer } from './loadPlayer'
import { createPlayer } from './player'
import { openWave, type Wave } from './wave'

vi.mock('./player')
vi.mock('./wave')

const tracks = ['drums', 'bass', 'vocals', 'guitar', 'piano'].map((name) => ({
  name,
  url: `/stems/${name}`,
}))

const signal = new AbortController().signal

describe('createLoadPlayer', () => {
  const contexts = vi.fn()
  const onLost = vi.fn()

  beforeEach(() => {
    vi.stubGlobal(
      'AudioContext',
      class {
        constructor(options: AudioContextOptions) {
          contexts(options)
        }
      },
    )
    vi.mocked(openWave).mockImplementation(
      async (file) => ({ rate: 48000, content: await file.text() }) as unknown as Wave,
    )
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    vi.clearAllMocks()
  })

  it('loads every stem in full and keeps their names', async () => {
    const fetcher = vi.fn<typeof fetch>(async (url) => new Response(`audio of ${url}`))

    await createLoadPlayer(fetcher)(tracks, signal, onLost)

    expect(vi.mocked(createPlayer).mock.calls[0][1]).toEqual(
      tracks.map(({ name, url }) => ({ name, wave: { rate: 48000, content: `audio of ${url}` } })),
    )
    expect(contexts).toHaveBeenCalledWith({ sampleRate: 48000 })
    expect(fetcher).toHaveBeenCalledWith('/stems/drums', { signal })
  })

  it('leaves the browser some connections for the rest of the page', async () => {
    let open = 0
    let most = 0
    const fetcher = vi.fn<typeof fetch>(async () => {
      most = Math.max(most, ++open)
      await new Promise((resolve) => setTimeout(resolve))
      open--
      return new Response('audio')
    })

    await createLoadPlayer(fetcher)(tracks, signal, onLost)

    expect(fetcher).toHaveBeenCalledTimes(tracks.length)
    expect(most).toBe(3)
  })

  const cutOff = () =>
    new Response(new ReadableStream({ start: (body) => body.error(new TypeError('cut')) }))

  it.each([
    ['does not get through', () => Promise.reject(new TypeError('Failed to fetch'))],
    ['finds no server', async () => new Response('', { status: 502 })],
    ['is cut off', async () => cutOff()],
  ])('loads only that stem again when a download %s', async (_, fail) => {
    const failures = [fail, fail]
    const fetcher = vi.fn<typeof fetch>(async (url) =>
      url === '/stems/bass' && failures.length > 0
        ? failures.pop()!()
        : new Response(`audio of ${url}`),
    )

    await createLoadPlayer(fetcher, 0)(tracks, signal, onLost)

    expect(vi.mocked(createPlayer).mock.calls[0][1]).toEqual(
      tracks.map(({ name, url }) => ({ name, wave: { rate: 48000, content: `audio of ${url}` } })),
    )
    expect(fetcher.mock.calls.filter(([url]) => url === '/stems/bass')).toHaveLength(3)
    expect(fetcher).toHaveBeenCalledTimes(tracks.length + 2)
    expect(onLost).toHaveBeenCalledWith(true)
    expect(onLost).toHaveBeenLastCalledWith(false)
  })

  it('says that the connection is lost until every stem is back', async () => {
    const othersLoaded = () => vi.mocked(openWave).mock.calls.length === tracks.length - 1
    const fetcher = vi.fn<typeof fetch>(async (url) =>
      url === '/stems/bass' && !othersLoaded() ? cutOff() : new Response('audio'),
    )

    await createLoadPlayer(fetcher, 0)(tracks, signal, onLost)

    const calls = onLost.mock.calls.map(([lost]) => lost)
    expect(calls.slice(calls.indexOf(true), -1)).not.toContain(false)
    expect(calls.at(-1)).toBe(false)
  })

  it('stops trying when nobody is interested any more', async () => {
    const controller = new AbortController()
    const fetcher = vi.fn<typeof fetch>(() => Promise.reject(new TypeError('Failed to fetch')))
    onLost.mockImplementationOnce(() => controller.abort())

    const loading = createLoadPlayer(fetcher, 0)(tracks, controller.signal, onLost)

    await expect(loading).rejects.toThrow()
    await new Promise((resolve) => setTimeout(resolve, 20))
    expect(fetcher).toHaveBeenCalledTimes(3)
    expect(onLost).toHaveBeenCalledOnce()
  })

  it.each([
    [404, 'This song is no longer on the server. Please upload it again.'],
    [500, 'Request failed: 500'],
  ])('rejects when the server answers with a %s', async (status, message) => {
    const fetcher = vi.fn<typeof fetch>(async () => new Response('', { status }))

    await expect(createLoadPlayer(fetcher, 0)(tracks, signal, onLost)).rejects.toThrow(message)
    expect(onLost).not.toHaveBeenCalled()
  })
})
