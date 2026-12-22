import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import type { Separation, SeparationApi } from './api'
import { fakeApi } from './test/fakeApi'
import { fakePlayer } from './test/fakePlayer'

function separation(overrides: Partial<Separation> = {}): Separation {
  return { id: 'abc', status: 'queued', stems: [], background: null, error: null, ...overrides }
}

function separatingApi(...updates: Separation[]): SeparationApi {
  return fakeApi({
    upload: vi.fn().mockResolvedValue(separation()),
    get: vi.fn().mockImplementation(() => Promise.resolve(updates.shift() ?? separation())),
  })
}

async function uploadSong(api: SeparationApi, load = fakePlayer().load) {
  const user = userEvent.setup()
  render(<App api={api} loadPlayer={load} pollIntervalMs={0} />)
  await user.upload(screen.getByLabelText('Song'), new File(['audio'], 'song.mp3', { type: 'audio/mpeg' }))
  await user.click(screen.getByRole('button', { name: 'Separate' }))
}

describe('App', () => {
  beforeEach(() => window.history.replaceState(null, '', '/'))

  it('disables separation until a song is chosen', () => {
    render(<App api={separatingApi()} loadPlayer={fakePlayer().load} pollIntervalMs={0} />)

    expect(screen.getByRole('button', { name: 'Separate' })).toBeDisabled()
  })

  it('uploads the chosen song', async () => {
    const api = separatingApi(separation({ status: 'done', stems: ['drums'] }))

    await uploadSong(api)

    expect(api.upload).toHaveBeenCalledWith(expect.objectContaining({ name: 'song.mp3' }))
  })

  it('says how far the separation is', async () => {
    await uploadSong(separatingApi(separation({ status: 'running' })))

    expect(await screen.findByText('Status: running')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Play' })).not.toBeInTheDocument()
  })

  it('polls until the separation is done, then opens the song', async () => {
    const api = separatingApi(
      separation({ status: 'running' }),
      separation({ status: 'done', stems: ['drums', 'guitar'] }),
    )

    await uploadSong(api)

    expect(await screen.findByText('guitar tab: queued')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Play' })).toBeInTheDocument()
    expect(screen.queryByText(/^Status:/)).not.toBeInTheDocument()
    expect(api.get).toHaveBeenCalledTimes(2)
  })

  it('remembers the separation in the url', async () => {
    await uploadSong(separatingApi(separation({ status: 'done', stems: ['drums'] })))

    await screen.findByRole('button', { name: 'Mixer' })
    expect(new URLSearchParams(window.location.search).get('separation')).toBe('abc')
  })

  it('resumes the separation found in the url', async () => {
    window.history.replaceState(null, '', '/?separation=xyz')
    const api = separatingApi(separation({ id: 'xyz', status: 'done', stems: ['bass'] }))

    render(<App api={api} loadPlayer={fakePlayer().load} pollIntervalMs={0} />)

    expect(await screen.findByText('bass tab: queued')).toBeInTheDocument()
    expect(api.get).toHaveBeenCalledWith('xyz')
  })

  it('shows why a separation failed', async () => {
    await uploadSong(separatingApi(separation({ status: 'failed', error: 'model exploded' })))

    expect(await screen.findByRole('alert')).toHaveTextContent('model exploded')
  })

  it('shows an error when the upload fails', async () => {
    const api = separatingApi()
    vi.mocked(api.upload).mockRejectedValue(new Error('Request failed: 500'))

    await uploadSong(api)

    expect(await screen.findByRole('alert')).toHaveTextContent('Request failed: 500')
  })
})
