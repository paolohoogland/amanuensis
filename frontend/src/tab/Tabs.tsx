import { useState } from 'react'
import type { SeparationApi } from '../api'
import { stemLabel, tabStems } from '../stems'
import { TabView } from './TabView'

type Props = {
  api: SeparationApi
  separationId: string
  stems: string[]
  pollIntervalMs: number
}

export function Tabs({ stems, ...props }: Props) {
  const choices = tabStems(stems)
  const [shown, setShown] = useState(choices[0])
  if (choices.length === 0) {
    return null
  }
  return (
    <section aria-label="Tab">
      <h2>Tab</h2>
      <div role="group" aria-label="Tab of">
        {choices.map((stem) => (
          <button
            key={stem}
            type="button"
            aria-pressed={stem === shown}
            onClick={() => setShown(stem)}
          >
            {stemLabel(stem)}
          </button>
        ))}
      </div>
      <TabView key={shown} stem={shown} {...props} />
    </section>
  )
}
