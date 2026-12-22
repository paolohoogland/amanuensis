import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { fakeApi } from '../test/fakeApi'
import { Tabs } from './Tabs'

function renderTabs(stems: string[]) {
  const api = fakeApi()
  render(<Tabs api={api} separationId="abc" stems={stems} pollIntervalMs={0} />)
  return api
}

describe('Tabs', () => {
  it('waits for the tab of the first stem with notes, without a click', async () => {
    const api = renderTabs(['drums', 'guitar_1', 'bass'])

    expect(await screen.findByText('guitar 1 tab: queued')).toBeInTheDocument()
    expect(api.getTab).toHaveBeenCalledWith('abc', 'guitar_1')
  })

  it('shows nothing when no stem has a tab', () => {
    renderTabs(['drums', 'vocals'])

    expect(screen.queryByRole('region', { name: 'Tab' })).not.toBeInTheDocument()
  })
})
