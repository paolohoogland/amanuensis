import { isBusy, type StemTab, type Tab } from '../api/client'
import type { Player } from '../mixer/player'
import { stemLabel } from '../shared/stems'
import { formatTime } from '../shared/time'
import { AlphaTab } from './AlphaTab'
import { toAlphaTex } from './alphaTex'

type Props = {
  stemTab: StemTab
  player: Player | null
}

export function TabView({ stemTab: { stem, status, error, tab }, player }: Props) {
  return (
    <>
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
