const TRANSCRIBABLE = new Set(['bass', 'guitar', 'guitar_1', 'guitar_2'])

export function stemLabel(stem: string): string {
  return stem.replaceAll('_', ' ')
}

export function isTranscribable(stem: string): boolean {
  return TRANSCRIBABLE.has(stem)
}

export function tabStems(stems: string[]): string[] {
  const transcribable = stems.filter(isTranscribable)
  return [
    ...transcribable.filter((stem) => stem !== 'bass'),
    ...transcribable.filter((stem) => stem === 'bass'),
  ]
}
