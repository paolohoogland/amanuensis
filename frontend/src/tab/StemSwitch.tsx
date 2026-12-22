import { stemLabel } from '../stems'

type Props = {
  stems: string[]
  shown: string
  onShow(stem: string): void
}

export function StemSwitch({ stems, shown, onShow }: Props) {
  return (
    <div role="group" aria-label="Tab of" className="stem-switch">
      {stems.map((stem) => (
        <button
          key={stem}
          type="button"
          aria-pressed={stem === shown}
          onClick={() => onShow(stem)}
        >
          {stemLabel(stem)}
        </button>
      ))}
    </div>
  )
}
