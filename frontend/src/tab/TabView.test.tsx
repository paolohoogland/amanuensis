import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import type { StemTab, Tab } from '../api'
import { fakeApi } from '../test/fakeApi'
import { TabView } from './TabView'

vi.mock('./AlphaTab', () => ({
  AlphaTab: ({ tex }: { tex: string }) => <pre aria-label="drawn tab">{tex}</pre>,
}))

const tab: Tab = {
  tuning: 'standard',
  strings: ['G2', 'D2', 'A1', 'E1'],
  bars: [
    { start: 0, beats: 4, tempo: 120, events: [{ slots: 16, tied: false, notes: [] }] },
  ],
  unplayable: [],
}

function renderView(stemTab: Partial<StemTab>) {
  const api = fakeApi({
    getTab: vi
      .fn()
      .mockResolvedValue({ stem: 'guitar_1', status: 'done', error: null, tab: null, ...stemTab }),
  })
  render(<TabView api={api} separationId="abc" stem="guitar_1" player={null} pollIntervalMs={0} />)
}

describe('TabView', () => {
  it.each(['queued', 'running'] as const)('says that the tab is %s', async (status) => {
    renderView({ status })

    expect(await screen.findByText(`guitar 1 tab: ${status}`)).toBeInTheDocument()
    expect(screen.queryByLabelText('drawn tab')).not.toBeInTheDocument()
  })

  it('draws the tab once it is written', async () => {
    renderView({ tab })

    expect(await screen.findByLabelText('drawn tab')).toHaveTextContent('\\tuning (G2 D2 A1 E1)')
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })

  it('says why there is no tab', async () => {
    renderView({ status: 'failed', error: 'no beats today' })

    expect(await screen.findByRole('alert')).toHaveTextContent('no beats today')
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })

  it('lists the notes left out of the tab', async () => {
    renderView({
      tab: {
        ...tab,
        unplayable: [
          { start: 12.3, name: 'C1' },
          { start: 65, name: 'B0' },
        ],
      },
    })

    expect(await screen.findByText('Notes left out because they cannot be played: 2')).toBeInTheDocument()
    expect(screen.getByText('C1 at 0:12')).toBeInTheDocument()
    expect(screen.getByText('B0 at 1:05')).toBeInTheDocument()
  })

  it('does not mention left out notes when there are none', async () => {
    renderView({ tab })

    await screen.findByLabelText('drawn tab')
    expect(screen.queryByText(/left out/)).not.toBeInTheDocument()
  })
})
