import { importer, model, Settings } from '@coderline/alphatab'
import { describe, expect, it } from 'vitest'
import type { Tab, TabBar, TabEvent } from '../api/client'
import { toAlphaTex } from './alphaTex'

const GUITAR = ['E4', 'B3', 'G3', 'D3', 'A2', 'E2']

const rest = (slots: TabEvent['slots']): TabEvent => ({ slots, tied: false, notes: [] })

const bar = (changes: Partial<TabBar> = {}): TabBar => ({
  start: 0,
  beats: 4,
  tempo: 120,
  events: [rest(16)],
  ...changes,
})

const tab = (changes: Partial<Tab> = {}): Tab => ({
  tuning: 'standard',
  strings: GUITAR,
  bars: [bar()],
  unplayable: [],
  ...changes,
})

function parse(source: Tab): model.Score {
  const reader = new importer.AlphaTexImporter()
  reader.initFromString(toAlphaTex(source), new Settings())
  return reader.readScore()
}

const staffOf = (score: model.Score) => score.tracks[0].staves[0]

const beatsOf = (score: model.Score, index = 0) => staffOf(score).bars[index].voices[0].beats

const placesOf = (score: model.Score, beat: model.Beat) =>
  beat.notes.map((note) => ({
    string: staffOf(score).tuning.length - note.string + 1,
    fret: note.fret,
  }))

describe('toAlphaTex', () => {
  it('draws one line per string and no standard notation', () => {
    const staff = staffOf(parse(tab()))

    expect(staff.showTablature).toBe(true)
    expect(staff.showStandardNotation).toBe(false)
  })

  it.each([
    ['guitar', GUITAR, [64, 59, 55, 50, 45, 40]],
    ['drop D guitar', ['E4', 'B3', 'G3', 'D3', 'A2', 'D2'], [64, 59, 55, 50, 45, 38]],
    ['bass', ['G2', 'D2', 'A1', 'E1'], [43, 38, 33, 28]],
  ])('tunes the strings of a %s', (_, strings, midi) => {
    expect(staffOf(parse(tab({ strings }))).tuning).toEqual(midi)
  })

  it('places every note of a chord on its string and fret', () => {
    const notes = [
      { string: 6, fret: 0 },
      { string: 5, fret: 12 },
      { string: 1, fret: 3 },
    ]
    const score = parse(tab({ bars: [bar({ events: [{ slots: 16, tied: false, notes }] })] }))

    const places = placesOf(score, beatsOf(score)[0])

    expect(places).toHaveLength(notes.length)
    expect(places).toEqual(expect.arrayContaining(notes))
  })

  it.each([
    [16, model.Duration.Whole, 0],
    [12, model.Duration.Half, 1],
    [8, model.Duration.Half, 0],
    [6, model.Duration.Quarter, 1],
    [4, model.Duration.Quarter, 0],
    [3, model.Duration.Eighth, 1],
    [2, model.Duration.Eighth, 0],
    [1, model.Duration.Sixteenth, 0],
  ] as const)('writes %s sixteenths as one length', (slots, duration, dots) => {
    const notes = [{ string: 1, fret: 5 }]
    const [beat] = beatsOf(parse(tab({ bars: [bar({ events: [{ slots, tied: false, notes }] })] })))

    expect([beat.duration, beat.dots]).toEqual([duration, dots])
  })

  it('writes an event without notes as a rest', () => {
    const [beat] = beatsOf(parse(tab()))

    expect(beat.isRest).toBe(true)
  })

  it('ties a held note to the one before it, across the bar line', () => {
    const notes = [{ string: 2, fret: 7 }]
    const score = parse(
      tab({
        bars: [
          bar({ events: [{ slots: 16, tied: false, notes }] }),
          bar({ events: [{ slots: 16, tied: true, notes }] }),
        ],
      }),
    )

    const [held] = beatsOf(score, 1)[0].notes

    expect(held.isTieDestination).toBe(true)
    expect(held.tieOrigin).toBe(beatsOf(score, 0)[0].notes[0])
    expect(held.fret).toBe(7)
  })

  it('keeps every bar and its number of beats', () => {
    const bars = [4, 4, 5, 3].map((beats) => bar({ beats }))

    const score = parse(tab({ bars }))

    expect(score.masterBars.map((master) => master.timeSignatureNumerator)).toEqual([4, 4, 5, 3])
    expect(score.masterBars.map((master) => master.timeSignatureDenominator)).toEqual([4, 4, 4, 4])
  })

  it('writes a new tempo only when it really changes', () => {
    const bars = [120.4, 124, 118, 140, 142].map((tempo) => bar({ tempo }))

    const score = parse(tab({ bars }))

    expect(
      score.masterBars.map((master) => master.tempoAutomations.map((change) => change.value)),
    ).toEqual([[120], [], [], [140], []])
  })

  it('ties every bar to its moment in the song, also before the song starts', () => {
    const bars = [-0.86, 0.28, 1.4].map((start) => bar({ start }))

    const points = parse(tab({ bars })).exportFlatSyncPoints()

    expect(points.map((point) => [point.barIndex, point.millisecondOffset])).toEqual([
      [0, -860],
      [1, 280],
      [2, 1400],
    ])
  })
})
