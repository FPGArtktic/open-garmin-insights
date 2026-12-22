/**
 * What the Charts screen and the Overview need to draw a series from the chart catalogue.
 *
 * The server sends SI and identifiers; this turns them into the displayed unit, a colour token
 * and the words for the active language. Nothing here computes a figure of its own: a value is
 * converted, never averaged, summed or fitted, so the chart shows exactly what the server and
 * the matching screen computed.
 */
import type { ChartMetricInfo, ChartSeries } from './api'
import { formatDayMonth, t } from './i18n/index.svelte'
import { sportColour, sportLabel } from './sport'
import {
  elevationUnit,
  longDistanceUnit,
  toDisplayDistance,
  toDisplayElevation,
  toDisplayWeight,
  weightUnit,
} from './units.svelte'

const DAY_MS = 86_400_000

/** Tick steps that land on whole days, or whole weeks for a weekly chart. */
export const DAY_STEPS = [1, 2, 5, 7, 14, 28, 91, 182, 365]
export const WEEK_STEPS = [7, 14, 28, 56, 91, 182, 364]

const HOURS = new Set(['weekly_duration_s', 'sleep_duration_s'])

/** One SI value as the number the axis shows. */
export function toDisplay(metric: string, value: number): number {
  if (metric === 'weekly_distance_m') return toDisplayDistance(value)
  if (metric === 'weekly_elevation_gain_m') return toDisplayElevation(value)
  if (metric === 'weight_kg') return toDisplayWeight(value)
  if (HOURS.has(metric)) return value / 3600
  return value
}

/** The unit symbol the axis is read in. An empty string for a count or a score. */
export function displayUnit(metric: string): string {
  if (metric === 'weekly_distance_m') return longDistanceUnit()
  if (metric === 'weekly_elevation_gain_m') return elevationUnit()
  if (metric === 'weight_kg') return weightUnit()
  if (HOURS.has(metric)) return t('units.hours')
  if (metric === 'hrv_last_night_ms') return t('units.ms')
  if (metric === 'resting_hr_bpm') return t('units.bpm')
  if (metric.endsWith('_kcal')) return t('units.kcal')
  return ''
}

/**
 * The colour a chart is drawn in.
 *
 * A weekly sum for one sport takes that sport's colour, as everywhere else. A measurement takes
 * its own metric token. A total over every sport, and energy, take the accent: neither is a sport
 * nor a status, and the accent is what the Nutrition screen already draws energy in.
 */
export function metricColour(metric: string, sport: string | null): string {
  if (metric.startsWith('weekly_')) return sport ? sportColour(sport) : 'var(--accent)'
  if (metric.startsWith('sleep_')) return 'var(--metric-sleep)'
  if (metric === 'hrv_last_night_ms') return 'var(--metric-hrv)'
  if (metric === 'resting_hr_bpm') return 'var(--metric-heart-rate)'
  if (metric === 'avg_stress') return 'var(--metric-stress)'
  if (metric === 'weight_kg') return 'var(--metric-weight)'
  return 'var(--accent)'
}

/** "Distance per week", or "Distance per week · Running" for one sport. */
export function chartTitle(metric: string, sport: string | null): string {
  const name = t(`charts.metric.${metric}`)
  return sport ? `${name} · ${sportLabel(sport)}` : name
}

/** "12 weeks" or "90 days", with the language's own plural. */
export function rangeLabel(info: Pick<ChartMetricInfo, 'period'>, range: number): string {
  return t(info.period === 'week' ? 'charts.weeks' : 'charts.days', { count: range })
}

/** The x values, y values and fitted line of a series, ready for `Chart`. */
export function chartData(series: ChartSeries) {
  const zero = Date.parse(series.first_day)
  const x = series.points.map((point) => Math.round((Date.parse(point.day) - zero) / DAY_MS))
  const y = series.points.map((point) =>
    point.value == null ? null : toDisplay(series.metric, point.value),
  )
  const fitted = series.fit
  // `first_value` is the fitted value on the first *measured* day, so the line is evaluated in
  // days from that day, not from the window's first day.
  const firstMeasured = x[0] ?? 0
  const fit = fitted
    ? x.map((day) =>
        toDisplay(series.metric, fitted.first_value + fitted.slope_per_day * (day - firstMeasured)),
      )
    : undefined
  return {
    x,
    y,
    fit,
    xFormat: (value: number) => formatDayMonth(new Date(zero + value * DAY_MS)),
    xIncrs: series.period === 'week' ? WEEK_STEPS : DAY_STEPS,
    xPad: series.period === 'week' ? 3.5 : 0.5,
  }
}

/** How many days hold a guessed part of what was eaten. */
export function estimatedDays(series: ChartSeries): number {
  return series.points.filter((point) => (point.estimated_kcal ?? 0) > 0).length
}
