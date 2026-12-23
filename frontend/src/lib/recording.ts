/**
 * Words for a gym session's sets and a pool swim's lengths, shared by both of their panels.
 *
 * The backend decides what is odd about a recording and returns the figure and the limit it was
 * held to; this module only says it in the active language. Nothing here judges a recording, so
 * the screen, the assistant and an MCP client cannot disagree about which set looks impossible.
 *
 * A pool length is written in the unit the pool was built in, never converted by the display
 * setting: a 25 m pool is 25 m in an imperial interface, and a 25-yard pool is 25 yd in a metric
 * one. It is a property of the pool, not a measurement this application made.
 */
import type { RecordingFlag } from './api'
import { formatDuration, formatNumber, t } from './i18n/index.svelte'
import type { Measure } from './units.svelte'

const METRES_PER_YARD = 0.9144

/** The strokes with a name of their own; anything else is shown as the file wrote it. */
const STROKES = ['freestyle', 'backstroke', 'breaststroke', 'butterfly', 'drill', 'mixed', 'im']

/** Up to two decimals, and none that are zero: a 33⅓-yard pool and a 25 m one read naturally. */
function trimmed(value: number): string {
  const rounded = Math.round(value * 100) / 100
  const digits = Number.isInteger(rounded) ? 0 : Number.isInteger(rounded * 10) ? 1 : 2
  return formatNumber(rounded, digits)
}

/** Why a set or a length was flagged, with its figure and the limit it went past. */
export function flagReason(flag: RecordingFlag): string {
  switch (flag.code) {
    case 'reps_too_fast':
      return t('recording.flag.reps_too_fast', {
        value: formatNumber(flag.value, 1),
        limit: formatNumber(flag.limit ?? 0),
      })
    case 'reps_too_slow':
      return t('recording.flag.reps_too_slow', {
        value: formatDuration(flag.value),
        limit: formatDuration(flag.limit ?? 0),
      })
    case 'set_too_long':
    case 'rest_too_long':
      return t(`recording.flag.${flag.code}`, {
        duration: formatDuration(flag.value),
        limit: formatDuration(flag.limit ?? 0),
      })
    case 'strokes_far_below_session':
    case 'strokes_far_above_session':
      // `count` selects the plural form of "strokes"; the median can be a half.
      return t(`recording.flag.${flag.code}`, {
        count: flag.value,
        median: trimmed(flag.median ?? 0),
      })
    default:
      // A code this interface has no sentence for is still shown, rather than hidden.
      return flag.code
  }
}

/**
 * The watch's guesses at an exercise, readable. They are the file's own words, `bench_press` and
 * the like, so they are not translated: translating a guess would make it look like ours.
 */
export function watchWords(words: string[]): string {
  return words.map((word) => word.replace(/_/g, ' ')).join(', ')
}

export function strokeLabel(stroke: string | null): string {
  if (!stroke || stroke === 'unknown') return t('pool.stroke.unknown')
  return STROKES.includes(stroke) ? t(`pool.stroke.${stroke}`) : stroke.replace(/_/g, ' ')
}

/** The pool's length in the unit it was built in, which the file states. */
export function formatPoolLength(metres: number, unit: string | null): Measure {
  return unit === 'statute'
    ? { value: trimmed(metres / METRES_PER_YARD), unit: t('units.yd') }
    : { value: trimmed(metres), unit: t('units.m') }
}
