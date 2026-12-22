import { isFinished, type SeparationApi, type Tab } from '../api'
import { formatTime } from '../mixer/time'
import { stemLabel } from '../stems'
import { AlphaTab } from './AlphaTab'
import { toAlphaTex } from './alphaTex'
import { useTab } from './useTab'

type Props = {
  api: SeparationApi
  separationId: string
  stem: string
  pollIntervalMs: number
}

export function TabView({ api, separationId, stem, pollIntervalMs }: Props) {
  const { stemTab, error } = useTab(api, separationId, stem, pollIntervalMs)

  return (
    <>
      {stemTab && !isFinished(stemTab.status) && (
        <p role="status">
          {stemLabel(stem)} tab: {stemTab.status}
        </p>
      )}
      {error && <p role="alert">{error}</p>}
      {stemTab?.tab && (
        <>
          <Unplayable notes={stemTab.tab.unplayable} />
          <AlphaTab tex={toAlphaTex(stemTab.tab)} />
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
      <summary>Notes that do not fit on the neck: {notes.length}</summary>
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
