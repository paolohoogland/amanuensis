import './StemSwitch.css'
import { isBusy, type StemTab } from '../api/client'
import { stemLabel } from '../shared/stems'
import type { Tabs } from './useTabs'

type Props = {
  stems: string[]
  tabs: Tabs
  shown: string
  onChoose(stem: string): void
}

export function StemSwitch({ stems, tabs, shown, onChoose }: Props) {
  return (
    <div role="group" aria-label="Tab of" className="stem-switch">
      {stems.map((stem) => {
        const tab = tabs[stem]
        return (
          <button
            key={stem}
            type="button"
            aria-pressed={stem === shown}
            disabled={stem !== shown && (tab === undefined || isBusy(tab.status))}
            onClick={() => onChoose(stem)}
          >
            {choiceLabel(stem, tab)}
          </button>
        )
      })}
    </div>
  )
}

function choiceLabel(stem: string, tab: StemTab | undefined): string {
  const label = stemLabel(stem)
  if (tab === undefined || tab.status === 'done') {
    return label
  }
  return tab.status === 'idle' ? `Write ${label}` : `${label}: ${tab.status}`
}
