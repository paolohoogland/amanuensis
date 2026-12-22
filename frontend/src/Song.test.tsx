import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { StrictMode } from 'react'
import { describe, expect, it, vi } from 'vitest'
import type { Separation, Status, StemTab, Tab } from './api'
import { Song } from './Song'
import { fakeApi } from './test/fakeApi'
import { fakePlayer } from './test/fakePlayer'

vi.mock('./tab/AlphaTab', () => ({
  AlphaTab: ({ tex }: { tex: string }) => <pre aria-label="drawn tab">{tex}</pre>,
}))

const separation: Separation = {
  id: 'abc',
  wanted: 'guitar',
  status: 'done',
  stems: ['drums', 'bass', 'guitar_1', 'guitar_2'],
  background: 'background',
  error: null,
}

const button = (name: string) => screen.getByRole('button', { name })
const mixer = () => screen.queryByRole('region', { name: 'Mixer' })
const loaded = () => waitFor(() => expect(button('Play')).toBeEnabled())

function written(stem: string): Tab {
  return { tuning: 'standard', strings: [stem], bars: [], unplayable: [] }
}

function songApi(statuses: Record<string, Status>) {
  const tabOf = (stem: string): StemTab => ({
    stem,
    status: statuses[stem],
    error: null,
    tab: statuses[stem] === 'done' ? written(stem) : null,
  })
  return fakeApi({
    getTab: vi.fn(async (_, stem) => tabOf(stem)),
    askTab: vi.fn(async (_, stem) => {
      statuses[stem] = 'queued'
      return tabOf(stem)
    }),
  })
}

async function renderSong(
  changes: Partial<Separation> = {},
  statuses: Record<string, Status> = { guitar_1: 'done', guitar_2: 'idle', bass: 'idle' },
) {
  const api = songApi(statuses)
  const fake = fakePlayer()
  const { unmount } = render(
    <Song
      api={api}
      loadPlayer={fake.load}
      separation={{ ...separation, ...changes }}
      pollIntervalMs={0}
    />,
  )
  await loaded()
  return { api, unmount, ...fake }
}

describe('Song', () => {
  describe('player', () => {
    it('loads every stem and the background', async () => {
      const { load } = await renderSong()

      expect(load).toHaveBeenCalledWith(
        ['drums', 'bass', 'guitar_1', 'guitar_2', 'background'].map((name) => ({
          name,
          url: `/separations/abc/stems/${name}`,
        })),
        expect.any(AbortSignal),
      )
    })

    it('says why the stems could not be loaded', async () => {
      const load = () => Promise.reject(new Error('drums: 404'))
      render(<Song api={fakeApi()} loadPlayer={load} separation={separation} pollIntervalMs={0} />)

      expect(await screen.findByRole('alert')).toHaveTextContent('drums: 404')
    })

    it('frees the audio when it goes away', async () => {
      const { load, player, unmount } = await renderSong()

      unmount()

      expect(player.close).toHaveBeenCalledOnce()
      expect(load.mock.calls[0][1].aborted).toBe(true)
    })

    it('keeps one player when React mounts it twice', async () => {
      const players = [fakePlayer(), fakePlayer()]
      let next = 0
      const load = vi.fn(async () => players[next++].player)

      render(
        <StrictMode>
          <Song api={fakeApi()} loadPlayer={load} separation={separation} pollIntervalMs={0} />
        </StrictMode>,
      )
      await loaded()

      expect(players[0].player.close).toHaveBeenCalledOnce()
      expect(players[1].player.close).not.toHaveBeenCalled()
    })
  })

  describe('tab', () => {
    const drawn = () => screen.getByLabelText('drawn tab')
    const names = () =>
      [...screen.getByRole('group', { name: 'Tab of' }).querySelectorAll('button')].map(
        (choice) => choice.textContent,
      )

    it('opens on the first guitar when a guitar was wanted', async () => {
      await renderSong()

      expect(await screen.findByLabelText('drawn tab')).toHaveTextContent('guitar_1')
      expect(button('guitar 1')).toHaveAttribute('aria-pressed', 'true')
      expect(names()).toEqual(['guitar 1', 'Write guitar 2', 'Write bass'])
    })

    it('opens on the bass when the bass was wanted', async () => {
      await renderSong({ wanted: 'bass' }, { guitar_1: 'idle', guitar_2: 'idle', bass: 'done' })

      expect(await screen.findByLabelText('drawn tab')).toHaveTextContent('bass')
      expect(button('bass')).toHaveAttribute('aria-pressed', 'true')
    })

    it('writes another tab while the current one stays', async () => {
      const statuses: Record<string, Status> = { guitar_1: 'done', guitar_2: 'idle', bass: 'idle' }
      const { api } = await renderSong({}, statuses)

      await userEvent.click(await screen.findByRole('button', { name: 'Write bass' }))

      expect(await screen.findByRole('button', { name: 'bass: queued' })).toBeDisabled()
      expect(api.askTab).toHaveBeenCalledExactlyOnceWith('abc', 'bass')
      expect(drawn()).toHaveTextContent('guitar_1')

      statuses.bass = 'done'
      await userEvent.click(await screen.findByRole('button', { name: 'bass' }))
      expect(drawn()).toHaveTextContent('bass')
      expect(button('guitar 1')).toHaveAttribute('aria-pressed', 'false')

      await userEvent.click(button('guitar 1'))
      expect(drawn()).toHaveTextContent('guitar_1')
      expect(api.askTab).toHaveBeenCalledOnce()
    })

    it('shows the tab that is asked for when there is none to keep', async () => {
      await renderSong(
        { wanted: 'bass', stems: ['drums', 'guitar_1', 'guitar_2'] },
        { guitar_1: 'idle', guitar_2: 'idle' },
      )
      await screen.findByText('Choose an instrument above to write its tab')

      await userEvent.click(button('Write guitar 2'))

      expect(await screen.findByText('guitar 2 tab: queued')).toBeInTheDocument()
    })

    it('shows why a tab failed', async () => {
      await renderSong({}, { guitar_1: 'done', guitar_2: 'idle', bass: 'failed' })

      await userEvent.click(await screen.findByRole('button', { name: 'bass: failed' }))

      expect(button('bass: failed')).toHaveAttribute('aria-pressed', 'true')
      expect(screen.queryByLabelText('drawn tab')).not.toBeInTheDocument()
    })

    it('says so when no stem has a tab', async () => {
      await renderSong({ stems: ['drums', 'vocals'] })

      expect(screen.getByText('This song has no guitar or bass')).toBeInTheDocument()
      expect(screen.queryByRole('group', { name: 'Tab of' })).not.toBeInTheDocument()
    })
  })

  describe('mixer', () => {
    async function openMixer(changes: Partial<Separation> = {}) {
      const song = await renderSong({ stems: ['drums', 'guitar_1'], ...changes })
      await userEvent.click(button('Mixer'))
      return song
    }

    it('opens and closes over the tab', async () => {
      await renderSong()
      expect(mixer()).not.toBeInTheDocument()

      await userEvent.click(button('Mixer'))
      expect(mixer()).toBeInTheDocument()
      expect(button('Mixer')).toHaveAttribute('aria-expanded', 'true')

      await userEvent.click(button('Mixer'))
      expect(mixer()).not.toBeInTheDocument()
    })

    it('keeps the music and the mix when it closes', async () => {
      const { player, volumes } = await openMixer()
      await userEvent.click(button('Play'))
      await userEvent.click(button('Mute guitar 1'))

      await userEvent.click(button('Mixer'))
      expect(player.pause).not.toHaveBeenCalled()
      expect(player.close).not.toHaveBeenCalled()
      expect(volumes.guitar_1).toBe(0)

      await userEvent.click(button('Mixer'))
      expect(button('Mute guitar 1')).toHaveAttribute('aria-pressed', 'true')
      expect(volumes.guitar_1).toBe(0)
    })

    it('mutes a single stem', async () => {
      const { volumes } = await openMixer()

      await userEvent.click(button('Mute guitar 1'))

      expect(volumes).toEqual({ drums: 1, guitar_1: 0, background: 1 })
    })

    it('plays only the soloed stem, without the background', async () => {
      const { volumes } = await openMixer()

      await userEvent.click(button('Solo drums'))
      expect(volumes).toEqual({ drums: 1, guitar_1: 0, background: 0 })

      await userEvent.click(button('Solo drums'))
      expect(volumes).toEqual({ drums: 1, guitar_1: 1, background: 1 })
    })

    it('changes the volume of a stem', async () => {
      const { volumes } = await openMixer({ background: null })

      fireEvent.change(screen.getByLabelText('guitar 1 volume'), { target: { value: '0.5' } })

      expect(volumes).toEqual({ drums: 1, guitar_1: 0.5 })
    })

    it('has no controls for the background', async () => {
      await openMixer()

      expect(screen.getAllByRole('listitem').map((item) => item.ariaLabel)).toEqual([
        'drums',
        'guitar 1',
      ])
    })
  })
})
