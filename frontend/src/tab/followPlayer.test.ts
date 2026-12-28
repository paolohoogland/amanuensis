import type { AlphaTabApi, synth } from '@coderline/alphatab'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { fakePlayer } from '../test/fakePlayer'
import { followPlayer } from './followPlayer'

function setup() {
  const output = {
    handler: undefined as synth.IExternalMediaHandler | undefined,
    updatePosition: vi.fn(),
  }
  let released: ((beat: object | null) => void) | undefined
  const tab = {
    isReadyForPlayback: true,
    playbackSpeed: 1,
    player: { output },
    play: vi.fn(),
    pause: vi.fn(),
    beatMouseUp: {
      on(listener: typeof released) {
        released = listener
        return () => (released = undefined)
      },
    },
  }
  const click = (time: number) => {
    output.handler?.seekTo(time)
    released?.({})
  }
  const { player, moveTo } = fakePlayer(120)
  const stop = followPlayer(tab as unknown as AlphaTabApi, player)
  return { tab, output, player, moveTo, stop, click, clickBesideTheNotes: () => released?.(null) }
}

const nextFrame = () => vi.advanceTimersToNextFrame()

describe('followPlayer', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => vi.useRealTimers())

  it('moves the cursor with the song', () => {
    const { output, moveTo } = setup()

    moveTo(1.5)
    nextFrame()
    moveTo(1.516)
    nextFrame()

    expect(output.updatePosition.mock.calls.slice(-2)).toEqual([[1500], [1516]])
  })

  it('leaves the cursor alone while the song stands still', () => {
    const { output } = setup()
    nextFrame()
    output.updatePosition.mockClear()

    nextFrame()

    expect(output.updatePosition).not.toHaveBeenCalled()
  })

  it('starts and stops the cursor with the player', async () => {
    const { tab, player } = setup()
    nextFrame()
    expect(tab.play).not.toHaveBeenCalled()

    await player.play()
    nextFrame()
    nextFrame()
    expect(tab.play).toHaveBeenCalledOnce()

    player.pause()
    nextFrame()
    expect(tab.pause).toHaveBeenCalledOnce()
  })

  it('moves the cursor at the speed of the song', async () => {
    const { tab, output, player, moveTo } = setup()
    const speeds: number[] = []
    output.updatePosition.mockImplementation(() => speeds.push(tab.playbackSpeed))

    await player.setSpeed(0.5)
    moveTo(1)
    nextFrame()

    expect(speeds).toEqual([0.5])
    expect(output.updatePosition).toHaveBeenLastCalledWith(1000)
  })

  it('keeps the song where it is when the speed of the tab changes', async () => {
    const { tab, output, player, clickBesideTheNotes } = setup()
    nextFrame()
    let speed = 1
    Object.defineProperty(tab, 'playbackSpeed', {
      get: () => speed,
      set: (value: number) => {
        speed = value
        output.handler!.seekTo(0)
      },
    })

    await player.setSpeed(0.75)
    nextFrame()
    clickBesideTheNotes()

    expect(speed).toBe(0.75)
    expect(player.seek).not.toHaveBeenCalled()
  })

  it('jumps in the song when a note is clicked', () => {
    const { output, player, click } = setup()
    nextFrame()

    click(30_000)

    expect(player.seek).toHaveBeenCalledWith(30)
    expect(output.handler!.backingTrackDuration).toBe(120_000)
  })

  it('ignores the jump that the tab makes by itself at the end', () => {
    const { output, player, moveTo } = setup()
    output.updatePosition.mockImplementation(() => output.handler!.seekTo(0))

    moveTo(120)
    nextFrame()

    expect(output.updatePosition).toHaveBeenCalledWith(120_000)
    expect(player.seek).not.toHaveBeenCalled()
  })

  it('keeps the song where it is when the tab goes back to its start by itself', () => {
    const { output, player, clickBesideTheNotes } = setup()
    nextFrame()

    output.handler!.seekTo(0)
    clickBesideTheNotes()

    expect(player.seek).not.toHaveBeenCalled()
  })

  it('ignores a click on a tab that is not ready', () => {
    const { tab, player, click } = setup()
    tab.isReadyForPlayback = false
    nextFrame()

    click(30_000)

    expect(player.seek).not.toHaveBeenCalled()
  })

  it('never lets the tab start or stop the song', () => {
    const { output, player } = setup()
    nextFrame()

    output.handler!.play()
    output.handler!.pause()

    expect(player.play).not.toHaveBeenCalled()
    expect(player.pause).not.toHaveBeenCalled()
  })

  it('waits until the tab is ready', () => {
    const { tab, output, moveTo } = setup()
    tab.isReadyForPlayback = false
    moveTo(3)
    nextFrame()
    expect(output.updatePosition).not.toHaveBeenCalled()

    tab.isReadyForPlayback = true
    nextFrame()
    expect(output.updatePosition).toHaveBeenCalledWith(3000)
  })

  it('lets go of the player when stopped', () => {
    const { output, player, moveTo, stop, click } = setup()
    nextFrame()
    output.updatePosition.mockClear()

    stop()
    moveTo(5)
    nextFrame()
    click(30_000)

    expect(output.updatePosition).not.toHaveBeenCalled()
    expect(player.seek).not.toHaveBeenCalled()
  })
})
