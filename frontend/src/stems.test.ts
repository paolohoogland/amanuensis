import { describe, expect, it } from 'vitest'
import { isTranscribable, stemLabel, tabStems } from './stems'

describe('stems', () => {
  it('turns stem names into readable labels', () => {
    expect(stemLabel('guitar_1')).toBe('guitar 1')
  })

  it.each([
    ['bass', true],
    ['guitar', true],
    ['guitar_1', true],
    ['guitar_2', true],
    ['drums', false],
    ['vocals', false],
  ])('knows whether %s can be transcribed', (stem, expected) => {
    expect(isTranscribable(stem)).toBe(expected)
  })

  it('puts the guitars before the bass, as their tabs are ready first', () => {
    expect(tabStems(['drums', 'bass', 'vocals', 'guitar_1', 'guitar_2'])).toEqual([
      'guitar_1',
      'guitar_2',
      'bass',
    ])
  })
})
