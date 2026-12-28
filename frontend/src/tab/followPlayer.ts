import type { AlphaTabApi, synth } from '@coderline/alphatab'
import type { Player } from '../mixer/player'

export function followPlayer(tab: AlphaTabApi, player: Player): () => void {
  const handler: synth.IExternalMediaHandler = {
    backingTrackDuration: player.duration * 1000,
    playbackRate: 1,
    masterVolume: 1,
    seekTo(time) {
      wanted = time
    },
    play: () => {},
    pause: () => {},
  }
  let wanted: number | null = null
  let playing = false
  let position: number | null = null

  function follow() {
    const output = tab.player?.output as synth.IExternalMediaSynthOutput | undefined
    if (!output || !tab.isReadyForPlayback) {
      return
    }
    if (output.handler !== handler) {
      output.handler = handler
    }
    if (tab.playbackSpeed !== player.speed()) {
      tab.playbackSpeed = player.speed()
    }
    if (player.playing() !== playing) {
      playing = !playing
      if (playing) {
        tab.play()
      } else {
        tab.pause()
      }
    }
    if (player.position() !== position) {
      position = player.position()
      output.updatePosition(position * 1000)
    }
  }

  const forgetClicks = tab.beatMouseUp.on((beat) => {
    if (beat && wanted !== null) {
      void player.seek(wanted / 1000)
    }
  })

  function nextFrame() {
    follow()
    frame = requestAnimationFrame(nextFrame)
  }
  let frame = requestAnimationFrame(nextFrame)
  return () => {
    forgetClicks()
    cancelAnimationFrame(frame)
  }
}
