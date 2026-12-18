/**
 * How a sport is presented: its colour, and whether it is measured in pace or
 * speed. A sport keeps the same colour on every screen, which is why the mapping
 * lives here and not in a component.
 */

import { t } from './i18n/index.svelte'

/** Sports a person covers ground on foot, so pace reads better than speed. */
const PACE_SPORTS = new Set(['running', 'walking', 'hiking', 'trail_running', 'treadmill'])

export function isPaceSport(sport: string): boolean {
  return PACE_SPORTS.has(sport)
}

/** The token holding this sport's colour, falling back to the neutral accent. */
export function sportColour(sport: string): string {
  const known = [
    'running',
    'cycling',
    'swimming',
    'walking',
    'hiking',
    'kayaking',
    'strength',
  ]
  return known.includes(sport) ? `var(--sport-${sport})` : 'var(--sport-other)'
}

/**
 * The sport's name in the active language. An unknown sport keeps its own identifier rather than
 * being flattened into "other": the data said what it was, so the interface says it too.
 */
export function sportLabel(sport: string): string {
  const key = `sport.${sport}`
  const translated = t(key)
  return translated === key ? sport.replace(/_/g, ' ') : translated
}
