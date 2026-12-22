import type { AlphaTabApi, synth } from '@coderline/alphatab'
import type { Player } from '../mixer/player'

export function followPlayer(tab: AlphaTabApi, player: Player): () => void {
  const handler: synth.IExternalMediaHandler = {
    backingTrackDuration: player.duration * 1000,
    playbackRate: 1,
    masterVolume: 1,
    seekTo(time) {
      if (!following) {
        void player.seek(time / 1000)
      }
    },
    play: () => {},
    pause: () => {},
  }
  let following = false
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

  function nextFrame() {
    following = true
    follow()
    following = false
    frame = requestAnimationFrame(nextFrame)
  }
  let frame = requestAnimationFrame(nextFrame)
  return () => cancelAnimationFrame(frame)
}
