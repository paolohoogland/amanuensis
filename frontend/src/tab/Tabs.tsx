import type { SeparationApi } from '../api'
import { isTranscribable } from '../stems'
import { TabView } from './TabView'

type Props = {
  api: SeparationApi
  separationId: string
  stems: string[]
  pollIntervalMs: number
}

export function Tabs({ stems, ...props }: Props) {
  const stem = stems.find(isTranscribable)
  if (stem === undefined) {
    return null
  }
  return (
    <section aria-label="Tab">
      <h2>Tab</h2>
      <TabView key={stem} stem={stem} {...props} />
    </section>
  )
}
