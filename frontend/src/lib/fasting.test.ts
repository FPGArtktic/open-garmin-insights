import { describe, expect, it } from 'vitest'
import {
  elapsedSeconds,
  formatHours,
  formatSpan,
  fromLocalInput,
  ringFraction,
  secondsToGoal,
  toLocalInput,
} from './fasting'

describe('elapsedSeconds', () => {
  it('is the difference of two instants, whatever offset the start was written with', () => {
    const now = Date.parse('2026-10-25T11:00:00Z')
    // 20:00 in Warsaw on the Saturday the clocks went back is 18:00 UTC: 17 hours, not 16.
    expect(elapsedSeconds('2026-10-24T20:00:00+02:00', now)).toBe(17 * 3600)
  })

  it('never goes below zero for a start a little ahead of this clock', () => {
    expect(elapsedSeconds('2026-12-27T12:00:30Z', Date.parse('2026-12-27T12:00:00Z'))).toBe(0)
  })

  it('is zero for a start it cannot read', () => {
    expect(elapsedSeconds('not a time', Date.now())).toBe(0)
  })
})

describe('ringFraction', () => {
  it('fills toward the goal and stays full past it', () => {
    expect(ringFraction(8 * 3600, 16)).toBe(0.5)
    expect(ringFraction(20 * 3600, 16)).toBe(1)
  })

  it('is empty with no goal, rather than full or undefined', () => {
    expect(ringFraction(5 * 3600, null)).toBe(0)
  })
})

describe('secondsToGoal', () => {
  it('counts down before the goal and below zero past it', () => {
    expect(secondsToGoal(15 * 3600, 16)).toBe(3600)
    expect(secondsToGoal(17 * 3600, 16)).toBe(-3600)
  })

  it('has no answer without a goal, so nothing shows a zero', () => {
    expect(secondsToGoal(3600, null)).toBeNull()
  })
})

describe('the datetime-local round trip', () => {
  it('reads a wall time back as the same wall time', () => {
    const instant = fromLocalInput('2026-12-27T06:45')
    expect(instant).not.toBeNull()
    expect(toLocalInput(instant!)).toBe('2026-12-27T06:45')
  })

  it('refuses an empty or malformed value instead of guessing', () => {
    expect(fromLocalInput('')).toBeNull()
    expect(fromLocalInput('27.12.2026 06:45')).toBeNull()
  })

  it('always sends an instant with its zone', () => {
    expect(fromLocalInput('2026-12-27T06:45')).toMatch(/Z$/)
  })
})

describe('formatHours', () => {
  it('uses Polish plural forms and the decimal comma', () => {
    expect(formatHours(1, 'pl')).toBe('1 godzina')
    expect(formatHours(22, 'pl')).toBe('22 godziny')
    expect(formatHours(16, 'pl')).toBe('16 godzin')
    expect(formatHours(16.5, 'pl')).toBe('16,5 godziny')
    expect(formatHours(16, 'en')).toBe('16 hours')
  })
})

describe('formatSpan', () => {
  it('writes hours and minutes, and drops a part that is zero', () => {
    expect(formatSpan(17 * 3600 + 5 * 60, 'en')).toBe('17 hr 5 min')
    expect(formatSpan(16 * 3600, 'en')).toBe('16 hr')
    expect(formatSpan(42 * 60, 'en')).toBe('42 min')
    expect(formatSpan(17 * 3600 + 5 * 60, 'pl')).toBe('17 godz. 5 min')
  })
})
