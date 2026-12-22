/**
 * The case these tests are about is a chart of a handful of things -- three activities, four
 * nights -- where uPlot steps the axis in halves and the default format rounds.
 */

import { describe, expect, it } from 'vitest'

import { faithfulLabels } from './axis'

/** The chart component's default: a plain, rounded number. */
const rounded = (value: number) => String(Math.round(value))

describe('faithfulLabels', () => {
  it('leaves out the label that would sit half a unit from the value it names', () => {
    // What uPlot picks for a series spanning 0 to 3: a step of 0.5.
    const splits = [0, 0.5, 1, 1.5, 2, 2.5, 3]
    expect(faithfulLabels(splits, 0.5, rounded)).toEqual([
      '0',
      null,
      '1',
      null,
      '2',
      null,
      '3',
    ])
  })

  it('never puts a number anywhere but on that number', () => {
    // The property the rule exists for, asserted over every step that rounds badly rather than
    // over the one case above: no label may read back as a value nearer another tick than its own.
    for (const step of [0.1, 0.2, 0.25, 0.5, 1, 2, 5]) {
      const splits = Array.from({ length: 21 }, (_, i) => Number((i * step).toFixed(10)))
      const labels = faithfulLabels(splits, step, rounded)
      // Paired by index rather than indexed inside the loop, so the split is a number and not
      // `number | undefined`: the strict indexing rule is on, and silencing it here would be
      // silencing it over the one arithmetic this test is about.
      for (const [split, label] of splits.map((s, i) => [s, labels[i]] as const)) {
        if (label == null) continue
        expect(Math.abs(Number(label) - split)).toBeLessThanOrEqual(step / 2)
      }
    }
  })

  it('keeps every label when the ticks are whole numbers, which is the usual case', () => {
    const splits = [90, 100, 110, 120, 130]
    expect(faithfulLabels(splits, 10, rounded)).toEqual(['90', '100', '110', '120', '130'])
  })

  it('leaves a label alone when it is not a number, because nothing here can place it', () => {
    // A pace: `4:05` is not something this function may judge, and a chart that formats pace
    // knows where its own labels belong.
    const pace = (seconds: number) =>
      `${Math.floor(seconds / 60)}:${String(Math.round(seconds % 60)).padStart(2, '0')}`
    const splits = [240, 250, 260]
    expect(faithfulLabels(splits, 10, pace)).toEqual(['4:00', '4:10', '4:20'])
  })

  it('leaves a decimal comma alone, because a Polish label does not read back as a number', () => {
    // `Number('0,3')` is NaN, so the rule cannot judge it and does not try. The chart that
    // formats to one decimal keeps every label it had.
    const oneDecimal = (value: number) => value.toFixed(1).replace('.', ',')
    expect(faithfulLabels([0, 0.5, 1], 0.5, oneDecimal)).toEqual(['0,0', '0,5', '1,0'])
  })

  it('judges nothing when uPlot did not say how far apart the ticks are', () => {
    const splits = [0, 0.5, 1]
    expect(faithfulLabels(splits, 0, rounded)).toEqual(['0', '1', '1'])
    expect(faithfulLabels(splits, Number.NaN, rounded)).toEqual(['0', '1', '1'])
  })
})
