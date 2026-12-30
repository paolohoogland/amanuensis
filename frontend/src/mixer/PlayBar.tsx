import { useEffect, useState } from 'react'
import './PlayBar.css'
import { formatTime } from '../shared/time'
import type { Player } from './player'
import { SPEEDS, type Speed } from './speed'

type Props = {
  player: Player | null
  error: string | null
}

const POSITION_MS = 100

export function PlayBar({ player, error }: Props) {
  const [playing, setPlaying] = useState(false)
  const [position, setPosition] = useState(0)
  const [speed, setSpeed] = useState<Speed>(1)
  const duration = player?.duration ?? 0

  useEffect(() => {
    if (player === null) {
      return
    }
    const timer = setInterval(() => {
      setPosition(player.position())
      if (playing && player.position() >= player.duration) {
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

  function changeSpeed(chosen: Speed) {
    void player?.setSpeed(chosen)
    setSpeed(chosen)
  }

  return (
    <div className="play-bar">
      <button type="button" disabled={player === null} onClick={togglePlayback}>
        {playing ? 'Pause' : 'Play'}
      </button>
      {(playing || position > 0) && (
        <button type="button" onClick={() => seek(0)}>
          Restart
        </button>
      )}
      <select
        aria-label="Speed"
        disabled={player === null}
        value={speed}
        onChange={(event) => changeSpeed(Number(event.target.value) as Speed)}
      >
        {SPEEDS.map((choice) => (
          <option key={choice} value={choice}>
            {choice}x
          </option>
        ))}
      </select>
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
      {player === null && error === null && <span role="status">Loading the stems</span>}
      {error && <span role="alert">{error}</span>}
    </div>
  )
}
