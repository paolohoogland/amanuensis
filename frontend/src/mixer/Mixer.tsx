import { useEffect, useState } from 'react'
import { anySoloed, createMix, isAudible, setVolume, toggleMute, toggleSolo } from './mix'
import { stemLabel } from '../stems'
import type { LoadPlayer, Track } from './loadPlayer'
import { formatTime } from './time'
import { usePlayer } from './usePlayer'

type Props = {
  loadPlayer: LoadPlayer
  tracks: Track[]
  background?: string
}

const BACKGROUND = 'background'
const POSITION_MS = 100

export function Mixer({ loadPlayer, tracks, background }: Props) {
  const { player, error } = usePlayer(
    loadPlayer,
    background ? [...tracks, { name: BACKGROUND, url: background }] : tracks,
  )
  const [mix, setMix] = useState(() => createMix(tracks.map((track) => track.name)))
  const [playing, setPlaying] = useState(false)
  const [position, setPosition] = useState(0)
  const duration = player?.duration ?? 0

  useEffect(() => {
    if (player === null) {
      return
    }
    for (const [name, { volume }] of Object.entries(mix)) {
      player.setVolume(name, isAudible(mix, name) ? volume : 0)
    }
    if (background) {
      player.setVolume(BACKGROUND, anySoloed(mix) ? 0 : 1)
    }
  }, [player, mix, background])

  useEffect(() => {
    if (player === null || !playing) {
      return
    }
    const timer = setInterval(() => {
      setPosition(player.position())
      if (player.position() >= player.duration) {
        player.pause()
        setPlaying(false)
      }
    }, POSITION_MS)
    return () => clearInterval(timer)
  }, [player, playing])

  function togglePlayback() {
    if (playing) {
      player?.pause()
    } else {
      player?.play().catch(() => setPlaying(false))
    }
    setPlaying(!playing)
  }

  function seek(time: number) {
    void player?.seek(time)
    setPosition(time)
  }

  return (
    <section aria-label="Mixer">
      <div>
        <button type="button" disabled={player === null} onClick={togglePlayback}>
          {playing ? 'Pause' : 'Play'}
        </button>
        <input
          type="range"
          aria-label="Position"
          disabled={player === null}
          min={0}
          max={duration}
          step={0.1}
          value={position}
          onChange={(event) => seek(Number(event.target.value))}
        />
        <span>
          {formatTime(position)} / {formatTime(duration)}
        </span>
      </div>
      {player === null && error === null && <p role="status">Loading the stems</p>}
      {error && <p role="alert">{error}</p>}
      <ul>
        {tracks.map((track) => {
          const label = stemLabel(track.name)
          return (
            <li key={track.name} aria-label={label}>
              <span>{label}</span>
              <button
                type="button"
                aria-label={`Mute ${label}`}
                aria-pressed={mix[track.name].muted}
                onClick={() => setMix((current) => toggleMute(current, track.name))}
              >
                M
              </button>
              <button
                type="button"
                aria-label={`Solo ${label}`}
                aria-pressed={mix[track.name].soloed}
                onClick={() => setMix((current) => toggleSolo(current, track.name))}
              >
                S
              </button>
              <input
                type="range"
                aria-label={`${label} volume`}
                min={0}
                max={1}
                step={0.01}
                value={mix[track.name].volume}
                onChange={(event) =>
                  setMix((current) => setVolume(current, track.name, Number(event.target.value)))
                }
              />
            </li>
          )
        })}
      </ul>
    </section>
  )
}
