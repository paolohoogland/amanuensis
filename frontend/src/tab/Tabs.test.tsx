import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { fakeApi } from '../test/fakeApi'
import { Tabs } from './Tabs'

function renderTabs(stems: string[]) {
  const api = fakeApi()
  render(<Tabs api={api} separationId="abc" stems={stems} pollIntervalMs={0} />)
  return api
}

const stemButton = (name: string) => screen.getByRole('button', { name })

describe('Tabs', () => {
  it('opens on the first guitar, without a click', async () => {
    const api = renderTabs(['drums', 'bass', 'guitar_1', 'guitar_2'])

    expect(await screen.findByText('guitar 1 tab: queued')).toBeInTheDocument()
    expect(stemButton('guitar 1')).toHaveAttribute('aria-pressed', 'true')
    expect(api.getTab).toHaveBeenCalledWith('abc', 'guitar_1')
  })

  it('offers every stem that has a tab, guitars first', () => {
    renderTabs(['drums', 'bass', 'guitar_1', 'guitar_2'])

    expect(screen.getAllByRole('button').map((button) => button.textContent)).toEqual([
      'guitar 1',
      'guitar 2',
      'bass',
    ])
  })

  it('switches to the tab of another stem', async () => {
    renderTabs(['bass', 'guitar'])
    await screen.findByText('guitar tab: queued')

    await userEvent.click(stemButton('bass'))

    expect(await screen.findByText('bass tab: queued')).toBeInTheDocument()
    expect(screen.queryByText('guitar tab: queued')).not.toBeInTheDocument()
    expect(stemButton('bass')).toHaveAttribute('aria-pressed', 'true')
    expect(stemButton('guitar')).toHaveAttribute('aria-pressed', 'false')
  })

  it('shows nothing when no stem has a tab', () => {
    renderTabs(['drums', 'vocals'])

    expect(screen.queryByRole('region', { name: 'Tab' })).not.toBeInTheDocument()
  })
})
