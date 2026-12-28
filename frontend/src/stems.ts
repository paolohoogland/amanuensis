const WITH_TAB = ['guitar', 'guitar_1', 'guitar_2', 'guitar_3', 'bass']

export function stemLabel(stem: string): string {
  return stem.replaceAll('_', ' ')
}

export function tabStems(stems: string[]): string[] {
  return WITH_TAB.filter((stem) => stems.includes(stem))
}
