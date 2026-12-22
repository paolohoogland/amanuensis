import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { StrictMode } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { fakePlayer } from '../test/fakePlayer'
import { Mixer } from './Mixer'

const tracks = [
  { name: 'drums', url: '/stems/drums' },
  { name: 'guitar', url: '/stems/guitar' },
]

const button = (name: string) => screen.getByRole('button', { name })

async function renderMixer({ background }: { background?: string } = {}) {
  const fake = fakePlayer(120)
  render(<Mixer loadPlayer={fake.load} tracks={tracks} background={background} />)
  await waitFor(() => expect(button('Play')).toBeEnabled())
  return fake
}

describe('Mixer', () => {
  it('loads every stem', async () => {
    const { load } = await renderMixer()

    expect(load).toHaveBeenCalledWith(tracks, expect.any(AbortSignal))
  })

  it('cannot play until the stems are loaded', () => {
    render(<Mixer loadPlayer={() => new Promise(() => {})} tracks={tracks} />)

    expect(button('Play')).toBeDisabled()
    expect(screen.getByLabelText('Position')).toBeDisabled()
    expect(screen.getByRole('status')).toHaveTextContent('Loading the stems')
  })

  it('says why the stems could not be loaded', async () => {
    render(<Mixer loadPlayer={() => Promise.reject(new Error('drums: 404'))} tracks={tracks} />)

    expect(await screen.findByRole('alert')).toHaveTextContent('drums: 404')
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })

  it('plays and pauses', async () => {
    const { player } = await renderMixer()

    await userEvent.click(button('Play'))
    expect(player.play).toHaveBeenCalledOnce()

    await userEvent.click(button('Pause'))
    expect(player.pause).toHaveBeenCalledOnce()
    expect(button('Play')).toBeInTheDocument()
  })

  it('offers to play again when playing fails', async () => {
    const { player } = await renderMixer()
    player.play.mockRejectedValue(new Error('not allowed'))

    await userEvent.click(button('Play'))

    expect(await screen.findByRole('button', { name: 'Play' })).toBeInTheDocument()
  })

  it('shows the position while playing', async () => {
    const { moveTo } = await renderMixer()

    await userEvent.click(button('Play'))
    moveTo(65)

    expect(await screen.findByText('1:05 / 2:00')).toBeInTheDocument()
  })

  it('stops when the song ends', async () => {
    const { player, moveTo } = await renderMixer()

    await userEvent.click(button('Play'))
    moveTo(120)

    expect(await screen.findByRole('button', { name: 'Play' })).toBeInTheDocument()
    expect(player.pause).toHaveBeenCalled()
  })

  it('jumps to another position', async () => {
    const { player } = await renderMixer()

    fireEvent.change(screen.getByLabelText('Position'), { target: { value: '30' } })

    expect(player.seek).toHaveBeenCalledWith(30)
    expect(screen.getByText('0:30 / 2:00')).toBeInTheDocument()
  })

  it('mutes a single stem', async () => {
    const { volumes } = await renderMixer()

    await userEvent.click(button('Mute guitar'))

    expect(button('Mute guitar')).toHaveAttribute('aria-pressed', 'true')
    expect(volumes).toEqual({ drums: 1, guitar: 0 })
  })

  it('silences the other stems when one is soloed', async () => {
    const { volumes } = await renderMixer()

    await userEvent.click(button('Solo drums'))

    expect(volumes).toEqual({ drums: 1, guitar: 0 })
  })

  it('changes the volume of a stem', async () => {
    const { volumes } = await renderMixer()

    fireEvent.change(screen.getByLabelText('guitar volume'), { target: { value: '0.5' } })

    expect(volumes).toEqual({ drums: 1, guitar: 0.5 })
  })

  it('shows readable stem names', () => {
    render(
      <Mixer
        loadPlayer={fakePlayer().load}
        tracks={[{ name: 'guitar_1', url: '/stems/guitar_1' }]}
      />,
    )

    expect(screen.getByText('guitar 1')).toBeInTheDocument()
    expect(button('Mute guitar 1')).toBeInTheDocument()
    expect(screen.getByLabelText('guitar 1 volume')).toBeInTheDocument()
  })

  it('plays the background with the stems, without controls', async () => {
    const { load, volumes } = await renderMixer({ background: '/stems/background' })

    expect(load.mock.calls[0][0]).toContainEqual({ name: 'background', url: '/stems/background' })
    expect(volumes).toEqual({ drums: 1, guitar: 1, background: 1 })
    expect(screen.queryByRole('button', { name: 'Mute background' })).not.toBeInTheDocument()
  })

  it('silences the background only while a stem is soloed', async () => {
    const { volumes } = await renderMixer({ background: '/stems/background' })

    await userEvent.click(button('Solo drums'))
    expect(volumes.background).toBe(0)

    await userEvent.click(button('Solo drums'))
    expect(volumes.background).toBe(1)
  })

  it('frees the audio when it goes away', async () => {
    const { load, player } = fakePlayer()
    const { unmount } = render(<Mixer loadPlayer={load} tracks={tracks} />)
    await waitFor(() => expect(button('Play')).toBeEnabled())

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
        <Mixer loadPlayer={load} tracks={tracks} />
      </StrictMode>,
    )
    await waitFor(() => expect(button('Play')).toBeEnabled())

    expect(players[0].player.close).toHaveBeenCalledOnce()
    expect(players[1].player.close).not.toHaveBeenCalled()
  })
})
