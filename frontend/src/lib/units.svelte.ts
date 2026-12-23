/**
 * Measurement, as distinct from language.
 *
 * Everything the backend sends is SI — metres, seconds, kilograms, degrees Celsius — because a
 * stored number must not depend on a setting that can change. This module is the only place that
 * converts, so switching the unit system can never leave half the interface in the other one.
 *
 * Metric is the default everywhere, including on a US locale: the device records metric and the
 * database stores metric, so metric is what the application is in until someone says otherwise.
 */

import { formatNumber, t } from './i18n/index.svelte'

export type UnitSystem = 'metric' | 'imperial'

export const UNIT_SYSTEMS: readonly UnitSystem[] = ['metric', 'imperial'] as const

/** Exact definitions, not approximations: these are the legal conversion factors. */
const METRES_PER_MILE = 1609.344
const METRES_PER_FOOT = 0.3048
const METRES_PER_YARD = 0.9144
const KILOGRAMS_PER_POUND = 0.45359237

const STORAGE_KEY = 'ogi-units'

function detect(): UnitSystem {
  if (typeof localStorage !== 'undefined') {
    const stored = localStorage.getItem(STORAGE_KEY)
    if (stored === 'metric' || stored === 'imperial') return stored
  }
  return 'metric'
}

const state = $state<{ units: UnitSystem }>({ units: detect() })

export function getUnits(): UnitSystem {
  return state.units
}

export function setUnits(units: UnitSystem): void {
  state.units = units
  if (typeof localStorage !== 'undefined') localStorage.setItem(STORAGE_KEY, units)
}

/** True when the person has not chosen yet, so the backend's setting may still win. */
export function unitsChosen(): boolean {
  return typeof localStorage !== 'undefined' && localStorage.getItem(STORAGE_KEY) !== null
}

export type Measure = { value: string; unit: string }

/**
 * A figure the device actually recorded, or null.
 *
 * For a distance or a speed, **zero and absent mean the same thing**. A watch writes `0.0`, not an
 * empty field, for an activity that covered no ground: every strength session measured here stores
 * `distance_m` and `avg_speed_mps` as exactly `0.0`. Showing "0 m" and "0.0 km/h" for one of those
 * reads as a measurement of nothing rather than the absence of a measurement, and the two screens
 * had already drifted apart over it. `formatPace` has refused a zero from the start; this is the
 * same rule, named once so the screens cannot disagree again.
 *
 * It is deliberately **not** applied to elevation. A flat run really does climb zero metres, and
 * that is a measurement, so a zero ascent stays a zero.
 */
export function recorded(value: number | null | undefined): number | null {
  return value == null || value === 0 ? null : value
}

/**
 * Distance, with the same threshold in both systems: below one kilometre metric shows metres, and
 * below one mile imperial shows yards, so a 400 m interval never reads as 0.25 of anything.
 */
export function formatDistance(metres: number): Measure {
  if (state.units === 'imperial') {
    return metres >= METRES_PER_MILE
      ? { value: formatNumber(metres / METRES_PER_MILE, 2), unit: t('units.mi') }
      : { value: formatNumber(metres / METRES_PER_YARD, 0), unit: t('units.yd') }
  }
  return metres >= 1000
    ? { value: formatNumber(metres / 1000, 2), unit: t('units.km') }
    : { value: formatNumber(metres, 0), unit: t('units.m') }
}

/** Elevation, which is feet in imperial at every magnitude a person climbs. */
export function formatElevation(metres: number): Measure {
  return { value: formatNumber(toDisplayElevation(metres), 0), unit: elevationUnit() }
}

/** Seconds per kilometre or per mile. The number a pace chart plots on its axis. */
export function paceSecondsPerUnit(metresPerSecond: number): number | null {
  if (!Number.isFinite(metresPerSecond) || metresPerSecond < 0.5) return null
  const metres = state.units === 'imperial' ? METRES_PER_MILE : 1000
  return metres / metresPerSecond
}

/** Pace as mm:ss. Like a duration it is never localised, and a standstill has no pace at all. */
export function formatPace(metresPerSecond: number): Measure {
  const unit = paceUnit()
  const seconds = paceSecondsPerUnit(metresPerSecond)
  if (seconds === null) return { value: '–', unit }
  const minutes = Math.floor(seconds / 60)
  const rest = Math.round(seconds % 60)
  const value = rest === 60 ? `${minutes + 1}:00` : `${minutes}:${String(rest).padStart(2, '0')}`
  return { value, unit }
}

/** Speed, for sports where a pace per unit distance is not how anyone thinks. */
export function formatSpeed(metresPerSecond: number): Measure {
  return { value: formatNumber(toDisplaySpeed(metresPerSecond), 1), unit: speedUnit() }
}

/** `/100 m`, or `/100 yd` under imperial. A pool length stays a pool length either way. */
export function swimPaceUnit(): string {
  return t(state.units === 'imperial' ? 'units.per100yd' : 'units.per100m')
}

/**
 * Swimming's own unit: minutes per 100 metres, or per 100 yards under imperial.
 *
 * A third case beside pace sports and speed sports, because a swimmer reads neither a pace per
 * kilometre nor a speed in km/h. **The 0.5 m/s floor in `paceSecondsPerUnit` deliberately does not
 * apply here**: the two pool sessions measured on 2026-12-20 average 0.301 and 0.409 m/s, so the
 * floor would render every one of them as a dash. A swim pace is computed from any positive speed;
 * zero and absent are still nothing, which `recorded()` handles before this is called.
 *
 * The 100 is a count of metres or yards, not a display choice, so the imperial case converts the
 * distance rather than the time: 100 yd is 91.44 m.
 */
export function swimPaceSeconds(metresPerSecond: number): number | null {
  if (!Number.isFinite(metresPerSecond) || metresPerSecond <= 0) return null
  const metres = state.units === 'imperial' ? 100 * METRES_PER_YARD : 100
  return metres / metresPerSecond
}

export function formatSwimPace(metresPerSecond: number): Measure {
  const unit = swimPaceUnit()
  const seconds = swimPaceSeconds(metresPerSecond)
  if (seconds === null) return { value: '–', unit }
  const minutes = Math.floor(seconds / 60)
  const rest = Math.round(seconds % 60)
  const value = rest === 60 ? `${minutes + 1}:00` : `${minutes}:${String(rest).padStart(2, '0')}`
  return { value, unit }
}

/* ------------------------------------------------------------------ */
/* Raw conversions. A chart axis needs a number, not a formatted label,  */
/* so these convert without formatting and without a locale.             */
/* ------------------------------------------------------------------ */

/** Speed in the displayed unit: km/h, or mph under imperial. */
export function toDisplaySpeed(metresPerSecond: number): number {
  return state.units === 'imperial'
    ? (metresPerSecond * 3600) / METRES_PER_MILE
    : metresPerSecond * 3.6
}

/**
 * A long distance in the displayed unit: kilometres, or miles under imperial.
 *
 * For an axis, which needs one unit for every tick: a week of 3 km and a week of 40 km are read
 * on the same scale, so the metres-below-a-kilometre switch of {@link formatDistance} does not
 * apply.
 */
export function toDisplayDistance(metres: number): number {
  return state.units === 'imperial' ? metres / METRES_PER_MILE : metres / 1000
}

/** The symbol that goes with {@link toDisplayDistance}. */
export function longDistanceUnit(): string {
  return t(state.units === 'imperial' ? 'units.mi' : 'units.km')
}

/** Altitude or ascent in the displayed unit: metres, or feet under imperial. */
export function toDisplayElevation(metres: number): number {
  return state.units === 'imperial' ? metres / METRES_PER_FOOT : metres
}

/**
 * A short length in the displayed unit at every magnitude: metres, or yards under imperial.
 *
 * For a distance per heartbeat, about a metre, where the switch to kilometres at a thousand that
 * {@link formatDistance} makes would never apply and a mile would print as 0.0007.
 */
export function toDisplayShortDistance(metres: number): number {
  return state.units === 'imperial' ? metres / METRES_PER_YARD : metres
}

/** The symbol that goes with {@link toDisplayShortDistance}. */
export function shortDistanceUnit(): string {
  return t(state.units === 'imperial' ? 'units.yd' : 'units.m')
}

/**
 * Climbing per distance: metres per kilometre, or feet per mile under imperial.
 *
 * Both halves of the ratio convert, so a hilly run reads 25 m/km in one system and 132 ft/mi in
 * the other rather than 82 ft/km, a unit nobody uses.
 */
export function toDisplayClimbRate(metresPerKilometre: number): number {
  return state.units === 'imperial'
    ? (metresPerKilometre * METRES_PER_MILE) / 1000 / METRES_PER_FOOT
    : metresPerKilometre
}

/** The symbol for the displayed distance unit at this magnitude, without a value. */
export function distanceUnit(metres = 1000): string {
  return formatDistance(metres).unit
}

/** The symbol for the displayed elevation unit. */
export function elevationUnit(): string {
  return t(state.units === 'imperial' ? 'units.ft' : 'units.m')
}

/** The symbol for the displayed pace unit. */
export function paceUnit(): string {
  return t(state.units === 'imperial' ? 'units.perMi' : 'units.perKm')
}

/** The symbol for the displayed speed unit. */
export function speedUnit(): string {
  return t(state.units === 'imperial' ? 'units.mph' : 'units.kmh')
}

/** Body weight. */
export function formatWeight(kilograms: number): Measure {
  return state.units === 'imperial'
    ? { value: formatNumber(kilograms / KILOGRAMS_PER_POUND, 1), unit: t('units.lb') }
    : { value: formatNumber(kilograms, 1), unit: t('units.kg') }
}

/** The unit a weight is read in, for a field's suffix and a chart's axis. */
export function weightUnit(): string {
  return state.units === 'imperial' ? t('units.lb') : t('units.kg')
}

/**
 * A stored weight as the number the display system shows it as -- unformatted, for an input.
 *
 * Separate from {@link formatWeight} on purpose: that one returns a string for reading, and a
 * string with a decimal comma cannot be typed back into the same field and compared.
 */
export function toDisplayWeight(kilograms: number): number {
  return state.units === 'imperial' ? kilograms / KILOGRAMS_PER_POUND : kilograms
}

/**
 * A typed weight back into kilograms, which is the only unit that is ever stored or sent.
 *
 * The exact legal factor, not a rounded one, and **no rounding of the result**: 165 lb is
 * 74.84274 kg, and rounding it to 74.8 would send back 164.9 lb -- so an athlete who reads
 * pounds would watch their own weight drift a little every time they saved it. The round trip
 * has to be exact in both directions, which it is only if nothing in the middle rounds.
 */
export function fromDisplayWeight(value: number): number {
  return state.units === 'imperial' ? value * KILOGRAMS_PER_POUND : value
}

/** Temperature, which Garmin records in Celsius. */
export function formatTemperature(celsius: number): Measure {
  return state.units === 'imperial'
    ? { value: formatNumber(celsius * 1.8 + 32, 0), unit: t('units.degF') }
    : { value: formatNumber(celsius, 0), unit: t('units.degC') }
}
