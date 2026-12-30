import './Mixer.css'
import { stemLabel } from '../shared/stems'
import { isAudible, setVolume, toggleMute, toggleSolo, type Mix } from './mix'

type Props = {
  mix: Mix
  onChange(update: (mix: Mix) => Mix): void
}

export function Mixer({ mix, onChange }: Props) {
  return (
    <section aria-label="Mixer" className="mixer">
      <ul>
        {Object.entries(mix).map(([stem, channel]) => {
          const label = stemLabel(stem)
          return (
            <li key={stem} aria-label={label}>
              <span>{label}</span>
              <button
                type="button"
                aria-label={`Mute ${label}`}
                aria-pressed={!isAudible(mix, stem)}
                onClick={() => onChange((current) => toggleMute(current, stem))}
              >
                M
              </button>
              <button
                type="button"
                aria-label={`Solo ${label}`}
                aria-pressed={channel.soloed}
                onClick={() => onChange((current) => toggleSolo(current, stem))}
              >
                S
              </button>
              <input
                type="range"
                aria-label={`${label} volume`}
                min={0}
                max={1}
                step={0.01}
                value={channel.volume}
                onChange={(event) => {
                  const volume = Number(event.target.value)
                  onChange((current) => setVolume(current, stem, volume))
                }}
              />
            </li>
          )
        })}
      </ul>
    </section>
  )
}
