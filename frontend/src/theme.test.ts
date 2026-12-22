import { beforeEach, describe, expect, it } from 'vitest'
import { systemTheme } from './test/systemTheme'
import { restoreTheme, toggleTheme } from './theme'

const shown = () => document.documentElement.style.colorScheme

describe('theme', () => {
  beforeEach(() => {
    localStorage.clear()
    restoreTheme()
  })

  it('follows the computer until one is chosen', () => {
    expect(shown()).toBe('')
  })

  it.each([
    ['light', 'dark'],
    ['dark', 'light'],
  ] as const)('turns a %s computer %s, and back', (system, other) => {
    systemTheme(system)

    toggleTheme()
    expect(shown()).toBe(other)

    toggleTheme()
    expect(shown()).toBe(system)
  })

  it('remembers the choice', () => {
    systemTheme('light')
    toggleTheme()
    document.documentElement.style.colorScheme = ''

    restoreTheme()

    expect(shown()).toBe('dark')
  })
})
