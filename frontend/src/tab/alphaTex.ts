import type { Tab, TabBar, TabEvent } from '../api/client'

const TEMPO_CHANGE = 0.08

const LENGTHS: Record<TabEvent['slots'], string> = {
  16: '1',
  12: '2 {d}',
  8: '2',
  6: '4 {d}',
  4: '4',
  3: '8 {d}',
  2: '8',
  1: '16',
}

export function toAlphaTex(tab: Tab): string {
  const header = ['\\track', '\\staff {tabs}', `\\tuning (${tab.strings.join(' ')})`]
  return [...header, ...writeBars(tab.bars)].join('\n')
}

function writeBars(bars: TabBar[]): string[] {
  let beats = 0
  let tempo = 0
  return bars.map((bar, index) => {
    const marks: string[] = []
    if (bar.beats !== beats) {
      beats = bar.beats
      marks.push(`\\ts (${beats} 4)`)
    }
    if (Math.abs(bar.tempo - tempo) > TEMPO_CHANGE * tempo) {
      tempo = bar.tempo
      marks.push(`\\tempo ${Math.round(tempo)}`)
    }
    marks.push(`\\sync (${index} 0 ${Math.round(bar.start * 1000)})`)
    return [...marks, ...bar.events.map(writeEvent), '|'].join(' ')
  })
}

function writeEvent({ slots, tied, notes }: TabEvent): string {
  const places = notes.map(({ string, fret }) => `${tied ? '-' : fret}.${string}`)
  return `${places.length > 0 ? `(${places.join(' ')})` : 'r'}.${LENGTHS[slots]}`
}
