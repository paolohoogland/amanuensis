import { vi } from 'vitest'

export function systemTheme(theme: 'light' | 'dark') {
  vi.stubGlobal('matchMedia', (query: string) => ({ matches: query.includes(theme) }))
}
