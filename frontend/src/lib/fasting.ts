/**
 * The fasting counter's arithmetic, kept apart from the screen so it can be tested.
 *
 * A fast is a span between two instants. The running counter is the current instant minus the
 * start, so a clock change in the night does not move it, a hidden tab loses nothing, and a
 * reload resumes exactly. Nothing here knows about stages of a fast: the ring shows hours and the
 * goal, which are facts, and nothing physiological (ADR 0032).
 */

/** Whole seconds from `startedAt` to `now`, never negative. */
export function elapsedSeconds(startedAt: string, now: number): number {
  const start = Date.parse(startedAt)
  if (!Number.isFinite(start)) return 0
  return Math.max(0, Math.floor((now - start) / 1000))
}

/** How much of the ring is filled, 0 to 1. Full past the goal; empty when there is no goal. */
export function ringFraction(elapsedS: number, goalHours: number | null): number {
  if (goalHours == null || goalHours <= 0) return 0
  return Math.min(1, Math.max(0, elapsedS / (goalHours * 3600)))
}

/**
 * Seconds left to the goal: positive before it, zero at it, negative past it. `null` with no
 * goal, because "remaining" has no meaning then and must not be shown as zero.
 */
export function secondsToGoal(elapsedS: number, goalHours: number | null): number | null {
  if (goalHours == null) return null
  return Math.round(goalHours * 3600) - elapsedS
}

function pad(value: number): string {
  return String(value).padStart(2, '0')
}

/**
 * An instant as the value of an `<input type="datetime-local">`: the computer's own wall time,
 * to the minute, which is what that input shows and edits.
 */
export function toLocalInput(instant: string | number): string {
  const date = new Date(instant)
  if (Number.isNaN(date.getTime())) return ''
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}`
  )
}

/**
 * The instant a `datetime-local` value names in the computer's own zone, as ISO 8601 in UTC,
 * or `null` for an empty or malformed value.
 *
 * ECMAScript reads a date-time without an offset as local time, and resolves a wall time that
 * does not exist -- 02:30 on the night the clocks go forward -- to the instant after the gap,
 * an hour later. A wall time that happens twice, on the night they go back, is read as the
 * first of the two. Both are the language's own rules, stated here rather than reinvented.
 */
export function fromLocalInput(value: string): string | null {
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?$/.test(value)) return null
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? null : date.toISOString()
}

/** A number of hours with its unit spelled out, plural forms and decimal comma from `Intl`. */
export function formatHours(hours: number, language: string): string {
  return new Intl.NumberFormat(language, {
    style: 'unit',
    unit: 'hour',
    unitDisplay: 'long',
    maximumFractionDigits: 1,
  }).format(hours)
}

/**
 * A length of time as hours and minutes, short units, for a list: "17 hr 5 min" in English and
 * "17 godz. 5 min" in Polish. Seconds are dropped: a past fast is read in minutes.
 */
export function formatSpan(seconds: number, language: string): string {
  const total = Math.max(0, Math.round(seconds / 60))
  const hours = Math.floor(total / 60)
  const minutes = total % 60
  const unit = (value: number, name: 'hour' | 'minute') =>
    new Intl.NumberFormat(language, { style: 'unit', unit: name, unitDisplay: 'short' }).format(
      value,
    )
  if (hours === 0) return unit(minutes, 'minute')
  return minutes === 0 ? unit(hours, 'hour') : `${unit(hours, 'hour')} ${unit(minutes, 'minute')}`
}

/** The goals offered as one tap each: the plans of the app the owner pointed at, in hours. */
export const OFFERED_GOALS = [16, 18, 20, 23] as const
