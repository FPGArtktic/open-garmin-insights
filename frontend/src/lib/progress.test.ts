/**
 * A progress figure arrives in SI and is converted only for display. These pin the conversions a
 * unit setting could silently break: a distance per heartbeat in yards, a run's speed as a pace on
 * an inverted axis, a ride's as a speed, and climbing as feet per mile rather than feet per km.
 */

import { beforeEach, describe, expect, it } from 'vitest'

import { setLanguage } from './i18n/index.svelte'
import { heldConstantParts, progressScale, writeClimb } from './progress'
import { setUnits } from './units.svelte'

beforeEach(() => {
  setLanguage('en')
  setUnits('metric')
})

describe('distance per heartbeat', () => {
  it('is metres per beat in metric', () => {
    const scale = progressScale('m_per_beat', 'running')
    expect(scale.toChart(1.1)).toBeCloseTo(1.1, 6)
    expect(scale.write(1.1)).toBe('1.10 m/beat')
    expect(scale.inverted).toBe(false)
  })

  it('is yards per beat in imperial, never miles', () => {
    setUnits('imperial')
    const scale = progressScale('m_per_beat', 'running')
    expect(scale.toChart(1.1)).toBeCloseTo(1.1 / 0.9144, 6)
    expect(scale.write(1.1)).toBe('1.20 yd/beat')
  })
})

describe('a speed', () => {
  it('is a pace on an upside-down axis for a run', () => {
    const scale = progressScale('mps', 'running')
    expect(scale.toChart(1000 / 300)).toBeCloseTo(300, 6)
    expect(scale.inverted).toBe(true)
    expect(scale.write(1000 / 300)).toBe('5:00 /km')
    expect(scale.tick?.(300)).toBe('5:00')
  })

  it('is a pace per mile in imperial', () => {
    setUnits('imperial')
    expect(progressScale('mps', 'running').toChart(1609.344 / 480)).toBeCloseTo(480, 6)
  })

  it('is a speed the right way up for a ride', () => {
    const scale = progressScale('mps', 'cycling')
    expect(scale.toChart(10)).toBeCloseTo(36, 6)
    expect(scale.inverted).toBe(false)
  })
})

describe('the other units', () => {
  it('writes a race time as a duration', () => {
    expect(progressScale('s', 'running').write(1500)).toBe('25:00')
  })

  it('writes decoupling with one decimal', () => {
    expect(progressScale('pct', 'running').write(4.84)).toBe('4.8 %')
  })

  it('writes a decimal comma in Polish', () => {
    setLanguage('pl')
    expect(progressScale('pct', 'running').write(4.84)).toBe('4,8 %')
  })
})

describe('climbing', () => {
  it('is metres per kilometre in metric', () => {
    expect(writeClimb(25)).toBe('25 m/km')
  })

  it('converts both halves in imperial: feet per mile', () => {
    setUnits('imperial')
    expect(writeClimb(25)).toBe('132 ft/mi')
  })
})

describe('what a series held constant', () => {
  const metres = (value: number) => `${value} m`

  it('names the rep length and says outdoors', () => {
    expect(heldConstantParts({ measure: 'speed', indoor: false, rep_m: 400 }, metres)).toEqual([
      'Reps of about 400 m',
      'Outdoors',
    ])
  })

  it('names power, and nothing it did not hold', () => {
    expect(heldConstantParts({ measure: 'power', indoor: true }, metres)).toEqual([
      'With power',
      'Indoors',
    ])
  })
})
