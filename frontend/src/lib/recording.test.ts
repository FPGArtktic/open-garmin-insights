/**
 * The words for a flagged set or length, and a pool's length in its own unit. The backend decides
 * what is odd; these only say it, so a test here checks the sentence carries the figures.
 */
import { beforeEach, describe, expect, it } from 'vitest'

import type { RecordingFlag } from './api'
import { setLanguage } from './i18n/index.svelte'
import { flagReason, formatPoolLength, strokeLabel, watchWords } from './recording'
import { setUnits } from './units.svelte'

function flag(code: string, value: number, extra: Partial<RecordingFlag> = {}): RecordingFlag {
  return { code, value, limit: null, median: null, ratio: null, ...extra }
}

beforeEach(() => {
  setLanguage('en')
  setUnits('metric')
})

describe('why a recording was flagged', () => {
  it('states the figure and the limit of a set counted too fast', () => {
    expect(flagReason(flag('reps_too_fast', 5.76, { limit: 2 }))).toContain('5.8')
    expect(flagReason(flag('reps_too_fast', 5.76, { limit: 2 }))).toContain('2')
  })

  it('writes the seconds of a slow set and a long rest as durations', () => {
    expect(flagReason(flag('reps_too_slow', 2098, { limit: 60 }))).toContain('34:58')
    expect(flagReason(flag('rest_too_long', 3375, { limit: 1800 }))).toContain('56:15')
    expect(flagReason(flag('rest_too_long', 3375, { limit: 1800 }))).toContain('30:00')
  })

  it('chooses the Polish plural for a length of strokes', () => {
    setLanguage('pl')
    expect(flagReason(flag('strokes_far_below_session', 2, { median: 20 }))).toMatch(/^2 ruchy/)
    expect(flagReason(flag('strokes_far_below_session', 9, { median: 20 }))).toMatch(/^9 ruchów/)
    expect(flagReason(flag('strokes_far_above_session', 40, { median: 20.5 }))).toContain('20,5')
  })

  it('shows a code it has no sentence for rather than hiding it', () => {
    expect(flagReason(flag('something_new', 1))).toBe('something_new')
  })
})

describe('a pool length', () => {
  it('stays in metres in an imperial interface', () => {
    setUnits('imperial')
    expect(formatPoolLength(25, 'metric')).toEqual({ value: '25', unit: 'm' })
  })

  it('reads a pool built in yards in yards in a metric interface', () => {
    expect(formatPoolLength(22.86, 'statute')).toEqual({ value: '25', unit: 'yd' })
    expect(formatPoolLength(30.48, 'statute')).toEqual({ value: '33.33', unit: 'yd' })
  })
})

describe('the watch\'s own words', () => {
  it('are made readable but not translated', () => {
    setLanguage('pl')
    expect(watchWords(['curl', 'bench_press'])).toBe('curl, bench press')
  })

  it('names the common strokes and keeps an unknown one as written', () => {
    expect(strokeLabel('breaststroke')).toBe('Breaststroke')
    expect(strokeLabel(null)).toBe('Unknown')
    expect(strokeLabel('im_by_round')).toBe('im by round')
  })
})
