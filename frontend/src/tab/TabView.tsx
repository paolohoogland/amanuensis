import { isBusy, type StemTab, type Tab } from '../api'
import type { Player } from '../mixer/player'
import { formatTime } from '../mixer/time'
import { stemLabel } from '../stems'
import { AlphaTab } from './AlphaTab'
import { toAlphaTex } from './alphaTex'

type Props = {
  stemTab: StemTab
  player: Player | null
}

export function TabView({ stemTab: { stem, status, error, tab }, player }: Props) {
  return (
    <>
      {status === 'idle' && <p>Choose an instrument above to write its tab</p>}
      {isBusy(status) && (
        <p role="status">
          {stemLabel(stem)} tab: {status}
        </p>
      )}
      {error && <p role="alert">{error}</p>}
      {tab && (
        <>
          <Unplayable notes={tab.unplayable} />
          <AlphaTab tex={toAlphaTex(tab)} player={player} />
        </>
      )}
    </>
  )
}

function Unplayable({ notes }: { notes: Tab['unplayable'] }) {
  if (notes.length === 0) {
    return null
  }
  return (
    <details>
      <summary>Notes left out because they cannot be played: {notes.length}</summary>
      <ul>
        {notes.map(({ start, name }) => (
          <li key={`${start} ${name}`}>
            {name} at {formatTime(start)}
          </li>
        ))}
      </ul>
    </details>
  )
}
