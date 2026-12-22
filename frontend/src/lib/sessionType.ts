/**
 * A session type in plain words: which sentence explains it, and which of the stored figures go
 * into that sentence.
 *
 * Every figure here was computed by the backend and stored with the answer (`features` and
 * `thresholds`); nothing is derived in the browser. This module only chooses the sentence and
 * names each figure's kind, so the screen can format it in the active language and unit system.
 * Kept free of formatting, so the choice of sentence -- the part most easily got wrong -- is
 * tested without a language or a unit system.
 */

import type { SessionTypeAnswer } from './api'

/** What a figure is, so the screen knows how to write it. */
export type FigureKind = 'rate' | 'duration' | 'distance' | 'bpm' | 'count' | 'date'

export interface Figure {
  kind: FigureKind
  value: number | string
}

export interface Explanation {
  /** An i18n key under `sessionType.why`. */
  key: string
  figures: Record<string, Figure>
}

/** Every type, in the order the override list offers them. */
export const SESSION_TYPES = [
  'recovery',
  'easy',
  'long',
  'tempo',
  'threshold',
  'intervals',
  'sprint',
  'race',
  'unclassified',
] as const

export type SessionTypeName = (typeof SESSION_TYPES)[number]

function number(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null
}

/**
 * Keep only the figures that are there. A sentence whose figure is missing is not chosen at all
 * (see `explain`), so a `null` never reaches a translation as the word "null".
 */
function figures(entries: Record<string, [FigureKind, unknown]>): Record<string, Figure> | null {
  const out: Record<string, Figure> = {}
  for (const [name, [kind, raw]] of Object.entries(entries)) {
    const value = kind === 'date' ? (typeof raw === 'string' ? raw : null) : number(raw)
    if (value == null) return null
    out[name] = { kind, value }
  }
  return out
}

/**
 * The sentence for the rules' answer, or `null` when there is no rules' answer to explain (the
 * athlete set a type before the rules ever ran) or the stored figures it needs are missing.
 */
export function explain(answer: SessionTypeAnswer): Explanation | null {
  const f = answer.features ?? {}
  const th = answer.thresholds ?? {}
  const byHeart = f.intensity === 'heart_rate'
  // Whether the rules judged effort by heart rate. Below half the moving time with a heart rate
  // they judged it by speed or power, and the sentence must not say otherwise.
  const heartKnown = (number(f.hr_coverage) ?? 0) >= 0.5 && number(f.mean_hr_bpm) != null
  const days = answer.window_days
  const pick = (key: string, entries: Record<string, [FigureKind, unknown]>) => {
    const found = figures(entries)
    return found ? { key, figures: found } : null
  }

  switch (answer.rule) {
    case 'too_short':
      return pick('tooShort', {
        moving: ['duration', f.moving_s],
        needed: ['duration', f.needed_s],
      })
    case 'no_speed':
      return pick('noSpeed', {})
    case 'no_power':
      return pick('noPower', {})
    case 'no_heart_rate':
      return pick('noHeartRate', {})
    case 'no_history':
      return pick('noHistory', {
        count: ['count', f.sessions],
        needed: ['count', f.needed],
        days: ['count', days],
      })
    case 'work_segments':
      return pick('workSegments', {
        count: ['count', f.segments],
        distance: ['distance', f.segment_m],
        rate: ['rate', f.segment_speed_mps],
        recovery: ['duration', f.recovery_s],
      })
    case 'short_fast_segments':
      return pick('shortFastSegments', {
        count: ['count', f.segments],
        duration: ['duration', f.segment_s],
        rate: ['rate', f.segment_speed_mps],
        days: ['count', days],
      })
    case 'long_duration':
      return pick('longDuration', {
        moving: ['duration', f.moving_s],
        median: ['duration', th.duration_median_s],
        days: ['count', days],
      })
    case 'sustained_faster':
    case 'sustained_fast': {
      const base = answer.rule === 'sustained_faster' ? 'sustainedFaster' : 'sustainedFast'
      // A paddle's block is held by heart rate: its speed followed the water, so it is not said.
      if (byHeart) {
        return pick(`${base}Heart`, {
          block: ['duration', f.block_s],
          hr: ['bpm', f.block_hr_bpm],
          days: ['count', days],
        })
      }
      if (number(f.block_hr_bpm) == null) {
        return pick(`${base}Pace`, {
          block: ['duration', f.block_s],
          rate: ['rate', f.block_speed_mps],
          days: ['count', days],
        })
      }
      return pick(base, {
        block: ['duration', f.block_s],
        rate: ['rate', f.block_speed_mps],
        hr: ['bpm', f.block_hr_bpm],
        days: ['count', days],
      })
    }
    case 'short_and_low':
      return pick(byHeart ? 'shortAndLowHeart' : heartKnown ? 'shortAndLow' : 'shortAndLowSpeed', {
        median: ['duration', th.duration_median_s],
        days: ['count', days],
      })
    case 'below_usual_effort':
      if (heartKnown && number(th.hr_fast) != null) {
        return pick('belowUsualEffort', {
          hr: ['bpm', f.mean_hr_bpm],
          hrFast: ['bpm', th.hr_fast],
          days: ['count', days],
        })
      }
      return pick('belowUsualEffortSpeed', { days: ['count', days] })
    case 'no_rule':
      return pick('noRule', {})
    default:
      return null
  }
}

/**
 * The sessions the athlete's levels came from, or `null` when there were none -- a session too
 * short to type was never compared with anything, and saying "compared with 0 sessions" would
 * claim a comparison that did not happen.
 */
export function basis(answer: SessionTypeAnswer): Explanation | null {
  if (!answer.window_sessions || !answer.window_first_day || !answer.window_last_day) return null
  if (answer.rule === 'no_history') return null
  return {
    key: 'basis',
    figures: {
      count: { kind: 'count', value: answer.window_sessions },
      first: { kind: 'date', value: answer.window_first_day },
      last: { kind: 'date', value: answer.window_last_day },
      days: { kind: 'count', value: answer.window_days },
    },
  }
}
