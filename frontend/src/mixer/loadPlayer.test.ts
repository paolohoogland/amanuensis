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

    await createLoadPlayer(fetcher)(tracks, signal)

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

    await createLoadPlayer(fetcher)(tracks, signal)

    expect(fetcher).toHaveBeenCalledTimes(tracks.length)
    expect(most).toBe(3)
  })

  it('rejects when a stem cannot be loaded', async () => {
    const fetcher = vi.fn<typeof fetch>(async () => new Response('', { status: 404 }))

    await expect(createLoadPlayer(fetcher)(tracks, signal)).rejects.toThrow('drums: 404')
  })
})
