import type { Instrument } from './api'

const WITH_TAB = ['guitar', 'guitar_1', 'guitar_2', 'bass']

export function stemLabel(stem: string): string {
  return stem.replaceAll('_', ' ')
}

export function tabStems(stems: string[]): string[] {
  return WITH_TAB.filter((stem) => stems.includes(stem))
}

export function instrumentOf(stem: string): Instrument {
  return stem === 'bass' ? 'bass' : 'guitar'
}
