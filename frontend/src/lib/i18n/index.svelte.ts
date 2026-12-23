/**
 * Translation and locale-aware formatting.
 *
 * Every user-visible string in the application comes from here; components contain no literals.
 * The backend sends error codes, never sentences, so `error.<code>` is where wording lives.
 *
 * Plural forms go through Intl.PluralRules rather than being concatenated, because Polish needs
 * one/few/many and "3 aktywność" is wrong in a way a number plus a noun cannot fix.
 */

import en from './en.json'
import pl from './pl.json'

export type Language = 'en' | 'pl'

export const LANGUAGES: readonly Language[] = ['en', 'pl'] as const

/** Plural categories each language must supply for a counted message. */
export const PLURAL_CATEGORIES: Record<Language, readonly string[]> = {
  en: ['one', 'other'],
  pl: ['one', 'few', 'many', 'other'],
}

type Tree = { [key: string]: string | Tree }

const dictionaries: Record<Language, Tree> = { en: en as Tree, pl: pl as Tree }

const STORAGE_KEY = 'ogi-language'

function detect(): Language {
  if (typeof localStorage !== 'undefined') {
    const stored = localStorage.getItem(STORAGE_KEY)
    if (stored === 'en' || stored === 'pl') return stored
  }
  if (typeof navigator !== 'undefined' && navigator.language?.toLowerCase().startsWith('pl')) {
    return 'pl'
  }
  return 'en'
}

const state = $state<{ language: Language }>({ language: detect() })

export function getLanguage(): Language {
  return state.language
}

export function setLanguage(language: Language): void {
  state.language = language
  if (typeof localStorage !== 'undefined') localStorage.setItem(STORAGE_KEY, language)
  if (typeof document !== 'undefined') document.documentElement.lang = language
}

function lookup(tree: Tree, key: string): string | Tree | undefined {
  let node: string | Tree | undefined = tree
  for (const part of key.split('.')) {
    if (typeof node !== 'object' || node === null) return undefined
    node = node[part]
  }
  return node
}

function interpolate(template: string, params?: Record<string, string | number>): string {
  if (!params) return template
  return template.replace(/\{(\w+)\}/g, (match, name: string) => {
    const value = params[name]
    return value === undefined ? match : String(value)
  })
}

/**
 * Translate `key`. Pass `count` to select a plural form.
 *
 * A missing key returns the key itself: a visible fault in the UI is easier to notice and fix
 * than a silently blank label.
 */
export function t(key: string, params?: Record<string, string | number>): string {
  const language = state.language
  const found = lookup(dictionaries[language], key) ?? lookup(dictionaries.en, key)
  if (found === undefined) return key

  if (typeof found === 'object') {
    if (params?.count === undefined) return key
    const count = Number(params.count)
    const category = new Intl.PluralRules(language).select(count)
    const chosen = found[category] ?? found.other ?? found.many ?? found.one
    if (typeof chosen !== 'string') return key
    // The plural rule needs the number; the sentence needs it grouped for the locale. Without
    // this, 300 003 rows reads as "300003 rows" in English and in Polish alike, while every
    // other figure in the interface goes through Intl.
    return interpolate(chosen, { ...params, count: formatNumber(count) })
  }
  return interpolate(found, params)
}

/* ------------------------------------------------------------------ */
/* Formatting. Polish uses a decimal comma, so Intl does all of it.     */
/* ------------------------------------------------------------------ */

export function formatNumber(value: number, fractionDigits = 0): string {
  return new Intl.NumberFormat(state.language, {
    minimumFractionDigits: fractionDigits,
    maximumFractionDigits: fractionDigits,
  }).format(value)
}

/**
 * A figure somebody typed, or `NaN`.
 *
 * The reverse of {@link formatNumber}, and it lives beside it so the two cannot disagree about a
 * separator. A decimal comma is accepted because `Intl` prints one in Polish, so a field that
 * refused to read it back would contradict the number shown next to it.
 *
 * An empty field is **not** zero. `Number('')` is 0, and with a `>= 0` guard that once stored a
 * product whose energy nobody typed as a product whose energy *is* zero -- a measurement, in a
 * diary whose one rule is that a figure either came from a product or is marked a guess. The
 * same mistake on the body-weight screen would save a weight of nothing.
 */
export function parseNumber(value: string): number {
  return value.trim() ? Number(value.replace(',', '.')) : Number.NaN
}

/**
 * A figure to put into a field somebody may edit and save: the language's decimal separator and
 * **no grouping**, so that {@link parseNumber} reads back exactly what was shown.
 *
 * {@link formatNumber} is for reading, and it groups thousands: "1,800" in English and "10 000"
 * in Polish. Filled into a field and saved untouched, the first came back as 1.8 -- the comma
 * taken for a decimal point -- and the second as nothing at all. That happened: the weekday
 * target form stored 1.8 kcal for a target of 1800. Six decimal places at most, so a stored
 * figure is shown as it was typed rather than rounded by the act of opening the form.
 */
export function formatEditable(value: number, maximumFractionDigits = 6): string {
  return new Intl.NumberFormat(state.language, { useGrouping: false, maximumFractionDigits }).format(
    value,
  )
}

/**
 * A date the backend sent, as the calendar day it means.
 *
 * `new Date('2026-05-10')` is parsed by ECMAScript as UTC midnight, and `Intl` then prints it in
 * the browser's own zone, which is the 9th of May anywhere west of Greenwich. But `local_date` is
 * already the day the importer resolved from the file's own UTC offset, so shifting it again
 * throws that work away and dates every activity a day early for half the world. A bare date is
 * therefore built as local midnight, which every zone prints as the day it says. A full timestamp
 * is an instant and keeps its own parsing.
 */
function parseDate(value: Date | string): Date {
  if (typeof value !== 'string') return value
  const bare = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value)
  // Not reactive state either way: a throwaway value handed straight to Intl and discarded, so
  // the reactive SvelteDate wrapper would add overhead and change nothing.
  if (bare) return new Date(Number(bare[1]), Number(bare[2]) - 1, Number(bare[3]))
  return new Date(value)
}

export function formatDate(value: Date | string, style: 'short' | 'long' = 'short'): string {
  return new Intl.DateTimeFormat(state.language, {
    dateStyle: style === 'long' ? 'long' : 'medium',
  }).format(parseDate(value))
}

/**
 * A date as day and month, for a chart axis.
 *
 * `formatDate` writes the year too, which on a tick is four characters that repeat on every one
 * of them. Measured on the Recovery screen: the full form overlapped into unreadable mush at
 * any tick density uPlot chose.
 */
export function formatDayMonth(value: Date | string): string {
  return new Intl.DateTimeFormat(state.language, {
    day: 'numeric',
    month: 'short',
  }).format(parseDate(value))
}

/**
 * A date **and** time the backend sent.
 *
 * Two backups written on one day differ only by the time, and choosing between them is the whole
 * point of the list, so the date alone is not enough there. A backup's `created_at` is always a
 * full timestamp, so this never takes the bare-date path above.
 */
export function formatDateTime(value: Date | string): string {
  return new Intl.DateTimeFormat(state.language, {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(parseDate(value))
}

/**
 * A file size.
 *
 * Binary multiples, because that is what a file manager shows, and the symbols are not
 * translated: `MB` reads the same in both languages, like `km` and `kg`. This has nothing to do
 * with the imperial setting - a byte is a byte in every unit system.
 */
export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${formatNumber(bytes)} B`
  if (bytes < 1024 * 1024) return `${formatNumber(bytes / 1024, 1)} kB`
  return `${formatNumber(bytes / (1024 * 1024), 1)} MB`
}

export function formatWeekday(value: Date | string): string {
  return new Intl.DateTimeFormat(state.language, { weekday: 'short' }).format(parseDate(value))
}

/**
 * The full name of a weekday numbered as the backend numbers it: Monday 0 through Sunday 6,
 * Python's `date.weekday()`, which is what `nutrition_target.weekday` holds. Neither of
 * JavaScript's own numberings is that one (`getDay()` is Sunday 0), so the name is read off a
 * date known to fall on that weekday -- 5 January 2026 was a Monday -- rather than computed.
 */
export function weekdayName(weekday: number): string {
  const day = String(5 + weekday).padStart(2, '0')
  return new Intl.DateTimeFormat(state.language, { weekday: 'long' }).format(
    parseDate(`2026-01-${day}`),
  )
}

/** Duration as h:mm:ss, or m:ss below an hour. Never localised: a clock reads the same. */
export function formatDuration(seconds: number): string {
  const total = Math.max(0, Math.round(seconds))
  const h = Math.floor(total / 3600)
  const m = Math.floor((total % 3600) / 60)
  const s = total % 60
  const pad = (n: number) => String(n).padStart(2, '0')
  return h > 0 ? `${h}:${pad(m)}:${pad(s)}` : `${m}:${pad(s)}`
}
