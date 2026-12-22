/**
 * The unit system converts for display only. Every figure that reaches this module is SI, so a
 * wrong factor here is a wrong number everywhere, and the factors are the legal exact ones.
 */

import { beforeEach, describe, expect, it } from 'vitest'

import { setLanguage } from './i18n/index.svelte'
import {
  formatDistance,
  formatElevation,
  formatPace,
  formatSpeed,
  formatSwimPace,
  formatTemperature,
  formatWeight,
  fromDisplayWeight,
  getUnits,
  paceSecondsPerUnit,
  recorded,
  setUnits,
  swimPaceSeconds,
  toDisplayElevation,
  toDisplayWeight,
  weightUnit,
  toDisplaySpeed,
} from './units.svelte'

beforeEach(() => {
  setLanguage('en')
  setUnits('metric')
})

describe('the default', () => {
  it('is metric, because the watch and the database are metric', () => {
    expect(getUnits()).toBe('metric')
  })
})

describe('a figure the device did not record', () => {
  it('treats zero and absent alike for a distance or a speed', () => {
    expect(recorded(null)).toBeNull()
    expect(recorded(undefined)).toBeNull()
    expect(recorded(0)).toBeNull()
    expect(recorded(-0)).toBeNull()
  })

  it('keeps every figure the device did record, however small', () => {
    expect(recorded(0.001)).toBe(0.001)
    expect(recorded(8987.17)).toBe(8987.17)
  })

  // The reason it exists: every strength session measured stores distance_m and avg_speed_mps as
  // exactly 0.0, not as an empty field, so without this a gym session reads "0 m" and "0.0 km/h".
  it('turns a gym session into a dash on both of the figures it fakes', () => {
    const gym = { distance_m: 0, avg_speed_mps: 0 }
    const metres = recorded(gym.distance_m)
    expect(metres == null ? '\u2013' : formatDistance(metres).value).toBe('\u2013')
    const speed = recorded(gym.avg_speed_mps)
    expect(speed == null ? '\u2013' : formatSpeed(speed).value).toBe('\u2013')
  })

  it('leaves a zero ascent alone, because a flat run really does climb nothing', () => {
    expect(formatElevation(0)).toEqual({ value: '0', unit: 'm' })
  })
})

describe('distance', () => {
  it('shows kilometres above a kilometre and metres below it', () => {
    expect(formatDistance(10400)).toEqual({ value: '10.40', unit: 'km' })
    expect(formatDistance(850)).toEqual({ value: '850', unit: 'm' })
  })

  it('shows miles above a mile and yards below it, on the same threshold', () => {
    setUnits('imperial')
    // 5 km is 3.11 miles; 400 m is 437 yards, which is how a track session is read.
    expect(formatDistance(5000)).toEqual({ value: '3.11', unit: 'mi' })
    expect(formatDistance(400)).toEqual({ value: '437', unit: 'yd' })
    // Exactly one mile is the boundary and belongs to miles.
    expect(formatDistance(1609.344)).toEqual({ value: '1.00', unit: 'mi' })
  })
})

describe('elevation', () => {
  it('is metres, or feet under imperial', () => {
    expect(formatElevation(305)).toEqual({ value: '305', unit: 'm' })
    setUnits('imperial')
    expect(formatElevation(304.8)).toEqual({ value: '1,000', unit: 'ft' })
    expect(toDisplayElevation(304.8)).toBeCloseTo(1000, 6)
  })
})

describe('pace and speed', () => {
  it('reads 3:20 per kilometre as 5:22 per mile for the same runner', () => {
    expect(formatPace(5)).toEqual({ value: '3:20', unit: '/km' })
    setUnits('imperial')
    expect(formatPace(5)).toEqual({ value: '5:22', unit: '/mi' })
  })

  it('has no pace at a standstill rather than a number approaching infinity', () => {
    expect(paceSecondsPerUnit(0)).toBeNull()
    expect(paceSecondsPerUnit(0.1)).toBeNull()
    expect(formatPace(0).value).toBe('\u2013')
  })

  it('converts speed with the exact mile', () => {
    expect(formatSpeed(10)).toEqual({ value: '36.0', unit: 'km/h' })
    setUnits('imperial')
    expect(formatSpeed(10)).toEqual({ value: '22.4', unit: 'mph' })
    expect(toDisplaySpeed(10)).toBeCloseTo(22.3694, 3)
  })
})

describe('weight and temperature', () => {
  it('converts with the exact pound and the Celsius formula', () => {
    expect(formatWeight(80)).toEqual({ value: '80.0', unit: 'kg' })
    expect(formatTemperature(20)).toEqual({ value: '20', unit: '\u00b0C' })
    setUnits('imperial')
    expect(formatWeight(80)).toEqual({ value: '176.4', unit: 'lb' })
    expect(formatTemperature(20)).toEqual({ value: '68', unit: '\u00b0F' })
    expect(formatTemperature(0)).toEqual({ value: '32', unit: '\u00b0F' })
  })
})

describe('the locale is separate from the unit system', () => {
  it('writes a decimal comma in Polish even in imperial', () => {
    setLanguage('pl')
    setUnits('imperial')
    expect(formatSpeed(10).value).toBe('22,4')
    expect(formatSpeed(10).unit).toBe('mph')
  })
})

describe('swim pace', () => {
  it('reads per 100 m, not in km/h', () => {
    // The two pool sessions in the measured corpus: 0.409 and 0.301 m/s.
    expect(formatSwimPace(0.409)).toEqual({ value: '4:04', unit: '/100 m' })
    expect(formatSwimPace(0.301)).toEqual({ value: '5:32', unit: '/100 m' })
  })

  it('ignores the 0.5 m/s floor that pace sports use', () => {
    // `paceSecondsPerUnit` refuses anything under 0.5 m/s, and every measured pool length is
    // under it. Applying that floor here would dash out the whole sport.
    expect(paceSecondsPerUnit(0.409)).toBeNull()
    expect(swimPaceSeconds(0.409)).toBeCloseTo(244.5, 1)
  })

  it('converts the distance, not the time, under imperial', () => {
    setUnits('imperial')
    // 100 yd is 91.44 m, so the same swimmer covers it in 0.9144 of the time.
    expect(swimPaceSeconds(1)).toBeCloseTo(91.44, 2)
    expect(formatSwimPace(0.409).unit).toBe('/100 yd')
  })

  it('refuses a zero or a negative, and keeps the unit', () => {
    expect(formatSwimPace(0)).toEqual({ value: '–', unit: '/100 m' })
    expect(formatSwimPace(-1)).toEqual({ value: '–', unit: '/100 m' })
    expect(swimPaceSeconds(0)).toBeNull()
  })

  it('does not translate the unit, because it is a symbol', () => {
    setLanguage('pl')
    expect(formatSwimPace(0.409).unit).toBe('/100 m')
  })
})

describe('a weight typed in pounds comes back as the same pounds', () => {
  beforeEach(() => {
    setUnits('metric')
    setLanguage('en')
  })

  it('round-trips exactly, because nothing in the middle rounds', () => {
    setUnits('imperial')
    // The whole point of the pair. An athlete who reads pounds types 165, the API stores
    // 74.84274 kg, and the field has to show 165 again -- not 164.9, which is what a weight
    // rounded to one decimal on its way in comes back as.
    const stored = fromDisplayWeight(165)
    expect(stored).toBeCloseTo(74.84274, 5)
    expect(toDisplayWeight(stored)).toBeCloseTo(165, 10)
  })

  it('shows the drift a rounded round trip would have caused', () => {
    setUnits('imperial')
    // Not a test of our code: a measurement of the fault the exactness prevents, kept so nobody
    // "tidies" the conversion by rounding it. 165 lb is 74.84274 kg; stored as 74.8 it reads
    // back as 164.91, so a tenth of a pound is lost on every save and never comes back.
    expect(toDisplayWeight(Math.round(fromDisplayWeight(165) * 10) / 10)).toBeCloseTo(164.906, 3)
  })

  it('changes nothing under metric', () => {
    expect(fromDisplayWeight(79.4)).toBe(79.4)
    expect(toDisplayWeight(79.4)).toBe(79.4)
  })

  it('names the unit without translating it', () => {
    expect(weightUnit()).toBe('kg')
    setUnits('imperial')
    expect(weightUnit()).toBe('lb')
    setLanguage('pl')
    expect(weightUnit()).toBe('lb')
  })
})
