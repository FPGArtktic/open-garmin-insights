/** Locale-aware formatting. Polish uses a decimal comma, which a hand-rolled formatter forgets. */

import { describe, expect, it } from 'vitest'

import {
  formatDuration,
  formatEditable,
  formatNumber,
  parseNumber,
  setLanguage,
  t,
  weekdayName,
} from './index.svelte'
import { formatDistance } from '../units.svelte'

describe('formatting', () => {
  it('formats a duration as a clock, dropping the hour when there is none', () => {
    expect(formatDuration(3245)).toBe('54:05')
    expect(formatDuration(5280)).toBe('1:28:00')
    expect(formatDuration(0)).toBe('0:00')
  })

  it('shows metres as kilometres only above a kilometre', () => {
    setLanguage('en')
    expect(formatDistance(10400)).toEqual({ value: '10.40', unit: 'km' })
    expect(formatDistance(850)).toEqual({ value: '850', unit: 'm' })
  })

  it('uses a decimal comma in Polish', () => {
    setLanguage('pl')
    expect(formatNumber(1234.5, 1)).toContain(',')
    expect(formatDistance(10400).value).toBe('10,40')
    setLanguage('en')
    expect(formatNumber(1234.5, 1)).toContain('.')
  })

  it('fills an editable field with what parseNumber reads back, grouping or not', () => {
    for (const language of ['en', 'pl'] as const) {
      setLanguage(language)
      for (const value of [1800, 2000, 12345, 120.5, 0.25, 33.333333]) {
        expect(parseNumber(formatEditable(value))).toBe(value)
      }
    }
    // Why it exists: the reading format groups, and the group separator does not survive a
    // parse. "1,800" is 1.8, and Polish "12 345" (a no-break space) is not a number.
    setLanguage('en')
    expect(parseNumber(formatNumber(1800))).toBe(1.8)
    setLanguage('pl')
    expect(Number.isNaN(parseNumber(formatNumber(12345)))).toBe(true)
    expect(formatEditable(120.5)).toBe('120,5')
    setLanguage('en')
  })

  it("names weekdays as the backend numbers them, Monday 0 to Sunday 6, not as getDay() does", () => {
    setLanguage('en')
    expect(weekdayName(0)).toBe('Monday')
    expect(weekdayName(5)).toBe('Saturday')
    expect(weekdayName(6)).toBe('Sunday')
    setLanguage('pl')
    expect(weekdayName(0)).toBe('poniedziałek')
    expect(weekdayName(6)).toBe('niedziela')
    setLanguage('en')
  })
})

describe('plural forms', () => {
  it('picks the Polish few form, which a number plus a noun would get wrong', () => {
    setLanguage('pl')
    expect(t('activity.count', { count: 1 })).toBe('1 aktywność')
    expect(t('activity.count', { count: 4 })).toBe('4 aktywności')
    expect(t('activity.count', { count: 12 })).toBe('12 aktywności')
  })

  it('picks the English forms', () => {
    setLanguage('en')
    expect(t('activity.count', { count: 1 })).toBe('1 activity')
    expect(t('activity.count', { count: 5 })).toBe('5 activities')
  })

  it('returns the key when a translation is missing, so the fault is visible', () => {
    expect(t('no.such.key')).toBe('no.such.key')
  })
})
