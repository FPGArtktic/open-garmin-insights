/**
 * The chart helpers convert and label; they never compute a figure. These tests hold them to
 * that: a value in is the same quantity out, in the displayed unit, and the fitted line drawn is
 * exactly the line the server described.
 */

import { beforeEach, describe, expect, it } from 'vitest'

import type { ChartSeries } from './api'
import { chartData, displayUnit, estimatedDays, metricColour, toDisplay } from './charts'
import { setLanguage } from './i18n/index.svelte'
import { setUnits } from './units.svelte'

beforeEach(() => {
  setLanguage('en')
  setUnits('metric')
})

function series(overrides: Partial<ChartSeries>): ChartSeries {
  return {
    metric: 'resting_hr_bpm',
    unit: 'bpm',
    period: 'day',
    marks: 'points',
    range: 30,
    sport: null,
    first_day: '2026-11-22',
    last_day: '2026-12-21',
    points: [],
    fit: null,
    days_with_data: 0,
    days_needed: 7,
    ...overrides,
  }
}

describe('toDisplay', () => {
  it('reads a weekly distance in kilometres, or miles under imperial', () => {
    expect(toDisplay('weekly_distance_m', 42_195)).toBeCloseTo(42.195, 6)
    setUnits('imperial')
    expect(toDisplay('weekly_distance_m', 1609.344)).toBeCloseTo(1, 9)
    expect(displayUnit('weekly_distance_m')).toBe('mi')
  })

  it('keeps one unit for every tick, even below a kilometre', () => {
    // formatDistance switches to metres below 1 km; an axis cannot, or 800 m and 8 km would be
    // drawn on one scale as 800 and 8.
    expect(toDisplay('weekly_distance_m', 800)).toBeCloseTo(0.8, 9)
    expect(displayUnit('weekly_distance_m')).toBe('km')
  })

  it('reads durations in hours and weights in the chosen system', () => {
    expect(toDisplay('weekly_duration_s', 5400)).toBe(1.5)
    expect(toDisplay('sleep_duration_s', 27_000)).toBe(7.5)
    setUnits('imperial')
    expect(toDisplay('weight_kg', 0.45359237)).toBeCloseTo(1, 9)
  })

  it('leaves a count, a score, a pulse and energy as they are', () => {
    for (const metric of ['weekly_activities', 'sleep_score', 'resting_hr_bpm', 'intake_kcal']) {
      expect(toDisplay(metric, 57)).toBe(57)
    }
    expect(displayUnit('weekly_activities')).toBe('')
    expect(displayUnit('balance_kcal')).toBe('kcal')
  })
})

describe('metricColour', () => {
  it('gives a sport its own colour and a total over every sport the accent', () => {
    expect(metricColour('weekly_distance_m', 'running')).toBe('var(--sport-running)')
    expect(metricColour('weekly_distance_m', null)).toBe('var(--accent)')
  })

  it('never borrows a status colour for a measurement', () => {
    for (const metric of ['resting_hr_bpm', 'hrv_last_night_ms', 'weight_kg', 'avg_stress']) {
      const colour = metricColour(metric, null)
      expect(colour).toMatch(/^var\(--metric-/)
    }
  })
})

describe('chartData', () => {
  it('counts x in days from the first day of the window, so a gap stays a gap', () => {
    const data = chartData(
      series({
        points: [
          { day: '2026-11-22', value: 50, complete: true, gaps: [], estimated_kcal: null },
          { day: '2026-11-25', value: 52, complete: true, gaps: [], estimated_kcal: null },
        ],
      }),
    )
    expect(data.x).toEqual([0, 3])
    expect(data.y).toEqual([50, 52])
  })

  it('draws the fit from the first measured day, as the server fitted it', () => {
    const data = chartData(
      series({
        points: [
          { day: '2026-12-01', value: 50, complete: true, gaps: [], estimated_kcal: null },
          { day: '2026-12-11', value: 48, complete: true, gaps: [], estimated_kcal: null },
        ],
        fit: {
          slope_per_day: -0.2,
          first_value: 50,
          last_value: 48,
          span_days: 10,
          change_over_span: -2,
        },
      }),
    )
    expect(data.x).toEqual([9, 19])
    expect(data.fit).toEqual([50, 48])
  })

  it('keeps a day nobody logged empty, never zero', () => {
    const data = chartData(
      series({
        metric: 'intake_kcal',
        marks: 'bars',
        points: [
          { day: '2026-12-20', value: null, complete: true, gaps: ['not_logged'], estimated_kcal: null },
          { day: '2026-12-21', value: 2100, complete: false, gaps: [], estimated_kcal: 300 },
        ],
      }),
    )
    expect(data.y).toEqual([null, 2100])
    expect(estimatedDays(series({ points: [] }))).toBe(0)
  })

  it('steps a weekly chart by whole weeks and pads half a week either side', () => {
    const data = chartData(series({ metric: 'weekly_distance_m', period: 'week', marks: 'bars' }))
    expect(data.xIncrs.every((step) => step % 7 === 0)).toBe(true)
    expect(data.xPad).toBe(3.5)
  })
})
