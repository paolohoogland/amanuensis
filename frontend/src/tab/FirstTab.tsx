import './FirstTab.css'
import { stemLabel } from '../shared/stems'

type Props = {
  stems: string[]
  onChoose(stem: string): void
}

export function FirstTab({ stems, onChoose }: Props) {
  return (
    <div role="group" aria-label="Which tab first?" className="first-tab">
      <h2>Which tab first?</h2>
      {stems.map((stem) => (
        <button key={stem} type="button" onClick={() => onChoose(stem)}>
          {stemLabel(stem)}
        </button>
      ))}
      <p>Not sure? Open the mixer and solo each one.</p>
    </div>
  )
}
