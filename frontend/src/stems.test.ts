import { describe, expect, it } from 'vitest'
import { stemLabel, tabStems } from './stems'

describe('stems', () => {
  it('turns stem names into readable labels', () => {
    expect(stemLabel('guitar_1')).toBe('guitar 1')
  })

  it('puts the guitars before the bass, as their tabs are ready first', () => {
    expect(tabStems(['bass', 'guitar_3', 'guitar_2', 'guitar_1'])).toEqual([
      'guitar_1',
      'guitar_2',
      'guitar_3',
      'bass',
    ])
  })

  it('leaves out the stems that have no tab', () => {
    expect(tabStems(['drums', 'bass', 'vocals', 'guitar', 'piano', 'other'])).toEqual([
      'guitar',
      'bass',
    ])
  })
})
