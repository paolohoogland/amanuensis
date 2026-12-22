import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import type { Separation, SeparationApi } from './api'
import { fakeApi } from './test/fakeApi'
import { fakePlayer } from './test/fakePlayer'

function separation(overrides: Partial<Separation> = {}): Separation {
  return {
    id: 'abc',
    wanted: 'guitar',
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

async function uploadSong(api: SeparationApi, load = fakePlayer().load, wanted = 'Guitar') {
  const user = userEvent.setup()
  render(<App api={api} loadPlayer={load} pollIntervalMs={0} />)
  await user.upload(screen.getByLabelText('Song'), song)
  await user.click(screen.getByRole('button', { name: wanted }))
}

describe('App', () => {
  beforeEach(() => window.history.replaceState(null, '', '/'))

  it('asks which tab to write first once a song is chosen', async () => {
    render(<App api={separatingApi()} loadPlayer={fakePlayer().load} pollIntervalMs={0} />)
    expect(screen.queryByRole('group', { name: 'Which tab first?' })).not.toBeInTheDocument()

    await userEvent.upload(screen.getByLabelText('Song'), song)

    expect(screen.getByRole('group', { name: 'Which tab first?' })).toBeInTheDocument()
  })

  it.each([
    ['Guitar', 'guitar'],
    ['Bass', 'bass'],
  ])('uploads the song for its %s', async (name, wanted) => {
    const api = separatingApi(separation({ status: 'done', stems: ['drums'] }))

    await uploadSong(api, undefined, name)

    expect(api.upload).toHaveBeenCalledExactlyOnceWith(
      expect.objectContaining({ name: 'song.mp3' }),
      wanted,
    )
    expect(screen.queryByRole('group', { name: 'Which tab first?' })).not.toBeInTheDocument()
  })

  it('does not take another song while one is being separated', async () => {
    await uploadSong(separatingApi())

    await userEvent.upload(screen.getByLabelText('Song'), song)

    expect(screen.getByRole('button', { name: 'Guitar' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Bass' })).toBeDisabled()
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
