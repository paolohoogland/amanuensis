import { fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { fakePlayer } from '../test/fakePlayer'
import { PlayBar } from './PlayBar'

const button = (name: string) => screen.getByRole('button', { name })
const speed = () => screen.getByRole('combobox', { name: 'Speed' })

function renderBar() {
  const fake = fakePlayer(120)
  render(<PlayBar player={fake.player} error={null} />)
  return fake
}

describe('PlayBar', () => {
  it('cannot play until the stems are loaded', () => {
    render(<PlayBar player={null} error={null} />)

    expect(button('Play')).toBeDisabled()
    expect(screen.getByLabelText('Position')).toBeDisabled()
    expect(screen.getByRole('status')).toHaveTextContent('Loading the stems')
  })

  it('says why the stems could not be loaded', () => {
    render(<PlayBar player={null} error="drums: 404" />)

    expect(screen.getByRole('alert')).toHaveTextContent('drums: 404')
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })

  it('plays and pauses', async () => {
    const { player } = renderBar()

    await userEvent.click(button('Play'))
    expect(player.play).toHaveBeenCalledOnce()

    await userEvent.click(button('Pause'))
    expect(player.pause).toHaveBeenCalledOnce()
    expect(button('Play')).toBeInTheDocument()
  })

  it('offers to play again when playing fails', async () => {
    const { player } = renderBar()
    player.play.mockRejectedValue(new Error('not allowed'))

    await userEvent.click(button('Play'))

    expect(await screen.findByRole('button', { name: 'Play' })).toBeInTheDocument()
  })

  it('shows the position while playing', async () => {
    const { moveTo } = renderBar()

    await userEvent.click(button('Play'))
    moveTo(65)

    expect(await screen.findByText('1:05 / 2:00')).toBeInTheDocument()
  })

  it('shows the position when a click on the tab moves it', async () => {
    const { moveTo } = renderBar()

    moveTo(65)

    expect(await screen.findByText('1:05 / 2:00')).toBeInTheDocument()
  })

  it('stops when the song ends', async () => {
    const { player, moveTo } = renderBar()

    await userEvent.click(button('Play'))
    moveTo(120)

    expect(await screen.findByRole('button', { name: 'Play' })).toBeInTheDocument()
    expect(player.pause).toHaveBeenCalled()
  })

  it('goes back to the start and keeps playing', async () => {
    const { player, moveTo } = renderBar()
    expect(screen.queryByRole('button', { name: 'Restart' })).not.toBeInTheDocument()

    await userEvent.click(button('Play'))
    moveTo(65)
    await userEvent.click(button('Restart'))

    expect(player.seek).toHaveBeenCalledWith(0)
    expect(player.pause).not.toHaveBeenCalled()
    expect(screen.getByText('0:00 / 2:00')).toBeInTheDocument()
  })

  it('can go back to the start while paused, until it is there', async () => {
    const { player, moveTo } = renderBar()
    moveTo(65)

    await userEvent.click(await screen.findByRole('button', { name: 'Restart' }))

    expect(player.seek).toHaveBeenCalledWith(0)
    expect(player.play).not.toHaveBeenCalled()
    expect(screen.queryByRole('button', { name: 'Restart' })).not.toBeInTheDocument()
  })

  it('cannot change the speed until the stems are loaded', () => {
    render(<PlayBar player={null} error={null} />)

    expect(speed()).toBeDisabled()
  })

  it('offers the three speeds and starts at the normal one', () => {
    renderBar()

    const names = within(speed()).getAllByRole('option').map((option) => option.textContent)
    expect(names).toEqual(['1x', '0.75x', '0.5x'])
    expect(speed()).toHaveDisplayValue('1x')
  })

  it.each([
    ['0.75x', 0.75],
    ['0.5x', 0.5],
  ])('plays at %s when it is chosen', async (name, value) => {
    const { player } = renderBar()

    await userEvent.selectOptions(speed(), name)

    expect(player.setSpeed).toHaveBeenLastCalledWith(value)
    expect(speed()).toHaveDisplayValue(name)
  })

  it('keeps playing when the speed changes', async () => {
    const { player } = renderBar()
    await userEvent.click(button('Play'))

    await userEvent.selectOptions(speed(), '0.5x')

    expect(button('Pause')).toBeInTheDocument()
    expect(player.pause).not.toHaveBeenCalled()
  })

  it('jumps to another position', () => {
    const { player } = renderBar()

    fireEvent.change(screen.getByLabelText('Position'), { target: { value: '30' } })

    expect(player.seek).toHaveBeenCalledWith(30)
    expect(screen.getByText('0:30 / 2:00')).toBeInTheDocument()
  })
})
