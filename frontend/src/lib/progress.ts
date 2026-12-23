/**
 * How a progress figure is drawn and written: which number goes on the chart, in which unit,
 * and which way up the axis reads.
 *
 * Every value arrives in SI with its unit named by the backend (`m_per_beat`, `mps`, `s`, ...),
 * and nothing is computed here beyond converting it for display. Kept apart from the screen so
 * the conversions -- the part a unit setting can silently break -- are tested on their own.
 */

import type { ProgressSeries, ProgressUnit } from './api'
import { formatDuration, formatNumber, t } from './i18n/index.svelte'
import { measureOf } from './sport'
import {
  elevationUnit,
  formatPace,
  formatSpeed,
  longDistanceUnit,
  paceSecondsPerUnit,
  paceUnit,
  shortDistanceUnit,
  speedUnit,
  toDisplayClimbRate,
  toDisplayShortDistance,
  toDisplaySpeed,
} from './units.svelte'

export interface ProgressScale {
  /** The number the chart plots, in the displayed unit, or `null` where there is none. */
  toChart: (value: number) => number | null
  /** The value written out with its unit, for the table and the sentence under a chart. */
  write: (value: number) => string
  /** The unit beside the chart. */
  unit: string
  /** A pace reads downwards: a smaller number is faster, so its axis is turned over. */
  inverted: boolean
  /** Formats a chart tick, when the default number formatting would be wrong for this unit. */
  tick?: (value: number) => string
}

/** The scale for one unit in one sport. `sport` decides only whether a speed is read as a pace. */
export function progressScale(unit: ProgressUnit, sport: string): ProgressScale {
  switch (unit) {
    case 'm_per_beat': {
      const perBeat = t('progress.unit.perBeat', { unit: shortDistanceUnit() })
      return {
        toChart: (value) => toDisplayShortDistance(value),
        write: (value) => `${formatNumber(toDisplayShortDistance(value), 2)} ${perBeat}`,
        unit: perBeat,
        inverted: false,
      }
    }
    case 'w_per_bpm':
      return {
        toChart: (value) => value,
        write: (value) => `${formatNumber(value, 2)} ${t('progress.unit.wattsPerBpm')}`,
        unit: t('progress.unit.wattsPerBpm'),
        inverted: false,
      }
    case 'pct':
      return {
        toChart: (value) => value,
        write: (value) => `${formatNumber(value, 1)} ${t('units.percent')}`,
        unit: t('units.percent'),
        inverted: false,
      }
    case 'mps':
      if (measureOf(sport) === 'pace') {
        return {
          toChart: (value) => paceSecondsPerUnit(value),
          write: (value) => {
            const pace = formatPace(value)
            return `${pace.value} ${pace.unit}`
          },
          unit: paceUnit(),
          inverted: true,
          tick: (value) => formatDuration(value),
        }
      }
      return {
        toChart: (value) => toDisplaySpeed(value),
        write: (value) => {
          const speed = formatSpeed(value)
          return `${speed.value} ${speed.unit}`
        },
        unit: speedUnit(),
        inverted: false,
      }
    case 'w':
      return {
        toChart: (value) => value,
        write: (value) => `${formatNumber(value, 0)} ${t('units.watt')}`,
        unit: t('units.watt'),
        inverted: false,
      }
    case 'bpm':
      return {
        toChart: (value) => value,
        write: (value) => `${formatNumber(value, 0)} ${t('units.bpm')}`,
        unit: t('units.bpm'),
        inverted: false,
      }
    case 's':
      return {
        toChart: (value) => value,
        write: (value) => formatDuration(value),
        unit: '',
        inverted: false,
        tick: (value) => formatDuration(value),
      }
  }
}

/** Climbing per distance, written in the displayed system: `25 m/km`, or `132 ft/mi`. */
export function writeClimb(metresPerKilometre: number): string {
  const value = formatNumber(toDisplayClimbRate(metresPerKilometre), 0)
  return `${value} ${elevationUnit()}/${longDistanceUnit()}`
}

/**
 * What every session in a series shares, in words: the rep length or the race distance, the
 * measure where it is power, and indoors or out. Each part is one the backend held constant;
 * nothing is added that it did not.
 */
export function heldConstantParts(
  held: ProgressSeries['held_constant'],
  writeDistance: (metres: number) => string,
): string[] {
  const parts: string[] = []
  if (held.rep_m != null) {
    parts.push(t('progress.held.repDistance', { distance: writeDistance(held.rep_m) }))
  }
  if (held.rep_s != null) {
    parts.push(t('progress.held.repDuration', { duration: formatDuration(held.rep_s) }))
  }
  if (held.distance_m != null) {
    parts.push(t('progress.held.raceDistance', { distance: writeDistance(held.distance_m) }))
  }
  if (held.measure === 'power') parts.push(t('progress.held.power'))
  parts.push(t(held.indoor ? 'progress.held.indoor' : 'progress.held.outdoor'))
  return parts
}
