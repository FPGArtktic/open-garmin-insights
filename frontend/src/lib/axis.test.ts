/**
 * The case these tests are about is a chart whose values span very little -- the altitude of a
 * flat run or a paddle -- where uPlot steps the axis below 1 and whole numbers cannot name the
 * ticks.
 */

import { describe, expect, it } from 'vitest'

import { decimalsForSpan, decimalsForStep } from './axis'

/** uPlot's increments are one, two or five times a power of ten. */
const UPLOT_STEPS = [
  0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 1000,
]

describe('decimalsForStep', () => {
  it('asks for none when the ticks are whole numbers, which is the usual case', () => {
    for (const step of [1, 2, 5, 10, 20, 50, 100, 1000]) {
      expect(decimalsForStep(step)).toBe(0)
    }
  })

  it('asks for one where the ticks are halves or fifths, which is the altitude case', () => {
    // The flattest activity in the author's corpus spans 1.4 m, so uPlot steps in halves.
    expect(decimalsForStep(0.5)).toBe(1)
    expect(decimalsForStep(0.2)).toBe(1)
    expect(decimalsForStep(0.1)).toBe(1)
  })

  it('asks for two where one would round the tick away', () => {
    expect(decimalsForStep(0.25)).toBe(2)
    expect(decimalsForStep(0.05)).toBe(2)
    expect(decimalsForStep(0.01)).toBe(2)
  })

  it('writes every tick exactly, which is the whole point', () => {
    // The property, over every increment uPlot can choose: a label rendered at this precision
    // reads back as the value it sits on. Nothing afterwards has to judge whether it moved.
    for (const step of UPLOT_STEPS) {
      const decimals = decimalsForStep(step)
      for (let i = 0; i < 12; i += 1) {
        const tick = step * i
        expect(Math.abs(Number(tick.toFixed(decimals)) - tick)).toBeLessThan(1e-9)
      }
    }
  })

  it('falls back to whole numbers when uPlot did not say how far apart the ticks are', () => {
    expect(decimalsForStep(0)).toBe(0)
    expect(decimalsForStep(-1)).toBe(0)
    expect(decimalsForStep(Number.NaN)).toBe(0)
    expect(decimalsForStep(Number.POSITIVE_INFINITY)).toBe(0)
  })
})

describe('decimalsForSpan', () => {
  it('leaves a wide series whole, so a pulse does not read 145.00', () => {
    expect(decimalsForSpan([40, 177])).toBe(0)
    expect(decimalsForSpan([0, 8039])).toBe(0)
  })

  it('gives a narrow series the decimals it needs', () => {
    expect(decimalsForSpan([115.2, 116.6])).toBe(1)
    expect(decimalsForSpan([1.21, 1.24])).toBe(3)
  })

  it('reads a flat series and an empty one as whole numbers', () => {
    expect(decimalsForSpan([75, 75, 75])).toBe(0)
    expect(decimalsForSpan([])).toBe(0)
  })

  it('ignores values that are not numbers, which a gap in a series leaves behind', () => {
    expect(decimalsForSpan([Number.NaN, 115.2, 116.6, Number.NaN])).toBe(1)
    expect(decimalsForSpan([Number.NaN])).toBe(0)
  })
})
