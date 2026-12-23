/**
 * How a sport is presented: its colour, and which of three ways it is measured.
 * A sport keeps the same colour on every screen, which is why the mapping lives
 * here and not in a component.
 */

import { t } from './i18n/index.svelte'

/**
 * How a sport's rate is read.
 *
 * Three cases, not two. A runner reads a pace per kilometre, a paddler reads a speed, and a
 * swimmer reads **neither**: minutes per 100 metres. Showing a swim in km/h is not a rounding
 * difference, it is a unit nobody in the sport uses.
 */
export type Measure = 'pace' | 'speed' | 'swimPace'

/** Sports a person covers ground on foot, so pace reads better than speed. */
const PACE_SPORTS = new Set(['running', 'walking', 'hiking', 'trail_running', 'treadmill'])

/**
 * Which rate this sport is measured in.
 *
 * Swimming covers open water as well as a pool: both are read per 100 m. `sub_sport` is what
 * separates a pool swim from open water, and it matters for SWOLF and the pool length, not for
 * the unit, so it is deliberately not consulted here.
 */
export function measureOf(sport: string): Measure {
  if (sport === 'swimming') return 'swimPace'
  return PACE_SPORTS.has(sport) ? 'pace' : 'speed'
}

/** Kept for the gallery and for callers that only ask the old question. */
export function isPaceSport(sport: string): boolean {
  return measureOf(sport) === 'pace'
}

/**
 * The token holding this sport's colour, falling back to the neutral accent.
 *
 * **`sub_sport` is needed, not optional.** A gym session's FIT `sport` is `training`, so a mapping
 * that reads `sport` alone can never reach `--sport-strength`: the token existed and nothing ever
 * used it. All five strength sessions in the measured corpus are `training` / `strength_training`.
 */
export function sportColour(sport: string, subSport?: string | null): string {
  const known = ['running', 'cycling', 'swimming', 'walking', 'hiking', 'kayaking', 'strength']
  const resolved = resolve(sport, subSport)
  return known.includes(resolved) ? `var(--sport-${resolved})` : 'var(--sport-other)'
}

/** One activity's sport, with a gym session told apart from the rest of `training`. */
function resolve(sport: string, subSport?: string | null): string {
  return subSport === 'strength_training' ? 'strength' : sport
}

/**
 * The sport's name in the active language. An unknown sport keeps its own identifier rather than
 * being flattened into "other": the data said what it was, so the interface says it too.
 *
 * Pass `subSport` where **one activity** is named -- a list row, a detail header -- so a gym
 * session reads as strength training rather than as "Training". A list of sports (the filter,
 * the chart builder, the progress screen) is keyed on the FIT `sport` alone, as the API and the
 * MCP tools are, and gives no `subSport`: there a gym session is one of the `training` group.
 */
export function sportLabel(sport: string, subSport?: string | null): string {
  const resolved = resolve(sport, subSport)
  const key = `sport.${resolved}`
  const translated = t(key)
  return translated === key ? resolved.replace(/_/g, ' ') : translated
}
