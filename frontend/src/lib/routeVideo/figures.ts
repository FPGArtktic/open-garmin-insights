/**
 * Which figures a route video shows, and their values at a frame (ADR 0028).
 *
 * Pure, so the rule that matters most here can be tested without a canvas: **a figure the
 * activity does not have is left out, and a value not known at a frame is shown as unknown,
 * never as 0.** A shared file carries whatever is drawn into it, and "0.0 km/h" or "0 m" in it
 * would be a made-up measurement with the athlete's name on the post.
 */
import type { RouteAnswer } from '../api'
import type { Counters } from './geometry'

export type FigureKey = 'distance' | 'moving' | 'average' | 'ascent'
export type Totals = RouteAnswer['totals']
export type FigureValues = Record<FigureKey, number | null>

function positive(value: number | null | undefined): number | null {
  return value !== null && value !== undefined && Number.isFinite(value) && value > 0
    ? value
    : null
}

/** The totals' average speed, or their distance over their moving time; else unknown. */
export function finalAverage(totals: Totals): number | null {
  const own = positive(totals.avg_speed_mps)
  if (own !== null) return own
  const distance = positive(totals.distance_m)
  const moving = positive(totals.moving_s)
  return distance !== null && moving !== null ? distance / moving : null
}

/** The figures this activity can show at all, in the order they are drawn. */
export function figuresShown(totals: Totals): FigureKey[] {
  const keys: FigureKey[] = []
  if (totals.distance_m !== null) keys.push('distance')
  if (totals.moving_s !== null) keys.push('moving')
  if (finalAverage(totals) !== null) keys.push('average')
  if (totals.ascent_m !== null) keys.push('ascent')
  return keys
}

/**
 * The values at a frame. While the marker travels they are the server's counters at its
 * position; in the last second they are the server's totals. With anything hidden, both cover
 * the drawn route only (ADR 0030), so no frame says how long a hidden stretch was; with the
 * radius off they are the activity's own, the ones its screen shows.
 * The average so far is distance over moving time, scaled by one constant so that it finishes
 * on the totals' own average, which the watch may have taken over its timer instead.
 */
export function valuesAt(totals: Totals, counters: Counters, finale: boolean): FigureValues {
  if (finale) {
    return {
      distance: totals.distance_m,
      moving: totals.moving_s,
      average: finalAverage(totals),
      ascent: totals.ascent_m,
    }
  }
  const own = positive(totals.avg_speed_mps)
  const distanceTotal = positive(totals.distance_m)
  const movingTotal = positive(totals.moving_s)
  const fromTotals =
    distanceTotal !== null && movingTotal !== null ? distanceTotal / movingTotal : null
  const correction = own !== null && fromTotals !== null ? own / fromTotals : 1
  const distance = positive(counters.distance_m)
  const moving = positive(counters.moving_s)
  return {
    distance: counters.distance_m,
    moving: counters.moving_s,
    average: distance !== null && moving !== null ? (distance / moving) * correction : null,
    ascent: counters.ascent_m,
  }
}
