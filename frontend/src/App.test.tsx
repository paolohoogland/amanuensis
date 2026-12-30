import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ConnectionError, type Separation, type SeparationApi } from './api/client'
import App from './App'
import { fakeApi } from './test/fakeApi'
import { fakePlayer } from './test/fakePlayer'
import { systemTheme } from './test/systemTheme'

function separation(overrides: Partial<Separation> = {}): Separation {
  return {
    id: 'abc',
    status: 'queued',
    stems: [],
    background: null,
    error: null,
    ...overrides,
  }
}

function separatingApi(...updates: Separation[]): SeparationApi {
  return fakeApi({
    upload: vi.fn().mockResolvedValue(separation()),
    get: vi.fn().mockImplementation(() => Promise.resolve(updates.shift() ?? separation())),
  })
}

const song = new File(['audio'], 'song.mp3', { type: 'audio/mpeg' })
const anotherSong = new File(['audio'], 'another.mp3', { type: 'audio/mpeg' })

async function uploadSong(api: SeparationApi, load = fakePlayer().load) {
  const user = userEvent.setup()
  render(<App api={api} loadPlayer={load} pollIntervalMs={0} />)
  await user.upload(screen.getByLabelText('Song'), song)
  await user.click(screen.getByRole('button', { name: 'Separate' }))
}

describe('App', () => {
  beforeEach(() => window.history.replaceState(null, '', '/'))

  it('switches between light and dark', async () => {
    systemTheme('light')
    render(<App api={separatingApi()} loadPlayer={fakePlayer().load} />)

    await userEvent.click(screen.getByRole('button', { name: 'Light / dark' }))

    expect(document.documentElement.style.colorScheme).toBe('dark')
  })

  it('separates the chosen song, once', async () => {
    const api = separatingApi(separation({ status: 'done', stems: ['drums'] }))
    render(<App api={api} loadPlayer={fakePlayer().load} pollIntervalMs={0} />)
    const button = screen.getByRole('button', { name: 'Separate' })
    expect(button).toBeDisabled()

    await userEvent.upload(screen.getByLabelText('Song'), song)
    await userEvent.click(button)

    await screen.findByRole('button', { name: 'Mixer' })
    expect(button).toBeDisabled()
    expect(api.upload).toHaveBeenCalledExactlyOnceWith(
      expect.objectContaining({ name: 'song.mp3' }),
    )
  })

  it('does not take another song while one is being separated', async () => {
    await uploadSong(separatingApi())

    await userEvent.upload(screen.getByLabelText('Song'), song)

    expect(screen.getByRole('button', { name: 'Separate' })).toBeDisabled()
  })

  it('says how far the separation is', async () => {
    const api = separatingApi()
    vi.mocked(api.get).mockResolvedValue(separation({ status: 'running' }))
    await uploadSong(api)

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

  it('says that the connection is lost, until it is back', async () => {
    const api = separatingApi()
    vi.mocked(api.get).mockRejectedValue(new ConnectionError())

    await uploadSong(api)
    expect(await screen.findByText('Connection lost, retrying…')).toBeInTheDocument()

    vi.mocked(api.get).mockResolvedValue(separation({ status: 'running' }))
    expect(await screen.findByText('Status: running')).toBeInTheDocument()
    expect(screen.queryByText('Connection lost, retrying…')).not.toBeInTheDocument()
  })

  it('takes the song again when the server no longer knows it', async () => {
    const api = separatingApi()
    vi.mocked(api.get).mockRejectedValue(new Error('upload again'))
    await uploadSong(api)
    expect(await screen.findByRole('alert')).toHaveTextContent('upload again')

    await userEvent.upload(screen.getByLabelText('Song'), anotherSong)

    expect(screen.getByRole('button', { name: 'Separate' })).toBeEnabled()
    expect(screen.queryByText(/^Status:/)).not.toBeInTheDocument()
  })

  it('shows an error when the upload fails', async () => {
    const api = separatingApi()
    vi.mocked(api.upload).mockRejectedValue(new Error('Request failed: 500'))

    await uploadSong(api)

    expect(await screen.findByRole('alert')).toHaveTextContent('Request failed: 500')
  })
})
