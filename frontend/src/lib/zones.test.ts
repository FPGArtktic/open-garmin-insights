/**
 * The ramp has to run cool to warm whatever the watch was set to, because the hardest zone being
 * the warmest colour is the whole point of colouring them.
 */

import { describe, expect, it } from 'vitest'

import { zoneBands, zoneColour, zoneRange } from './zones'

describe('zoneColour', () => {
  it('keeps zone 0 neutral, because it means "below the first zone"', () => {
    expect(zoneColour(0, 7)).toBe('var(--zone-0)')
    expect(zoneColour(0, 6)).toBe('var(--zone-0)')
  })

  it('spans the full ramp for the seven zones a Garmin file reports', () => {
    const colours = [0, 1, 2, 3, 4, 5, 6].map((index) => zoneColour(index, 7))
    expect(colours).toEqual([
      'var(--zone-0)',
      'var(--zone-1)',
      'var(--zone-2)',
      'var(--zone-3)',
      'var(--zone-4)',
      'var(--zone-5)',
      'var(--zone-6)',
    ])
  })

  it('still reaches the warmest step when the watch reports fewer zones', () => {
    // Five zones (0 plus four): the hardest must be the warmest, not stop at orange.
    expect(zoneColour(4, 5)).toBe('var(--zone-6)')
    expect(zoneColour(1, 5)).toBe('var(--zone-2)')
    // And more zones than the ramp has steps must not wrap round to the cold end.
    expect(zoneColour(9, 10)).toBe('var(--zone-6)')
  })
})

describe('zoneBands', () => {
  const zones = [
    { zone_index: 0, lower_bpm: 0, upper_bpm: 94 },
    { zone_index: 1, lower_bpm: 94, upper_bpm: 113 },
    { zone_index: 2, lower_bpm: 113, upper_bpm: null },
  ]

  it('orders by the athlete\u2019s own bounds and leaves the top zone open', () => {
    const bands = zoneBands(zones)
    expect(bands.map((b) => b.from)).toEqual([0, 94, 113])
    expect(bands.at(-1)?.to).toBeNull()
  })

  it('drops a zone with no lower bound rather than placing it at nought', () => {
    const bands = zoneBands([...zones, { zone_index: 3, lower_bpm: null, upper_bpm: 200 }])
    expect(bands).toHaveLength(3)
  })
})

describe('zoneRange', () => {
  it('writes a bounded zone as a range and the top zone as open-ended', () => {
    expect(zoneRange({ lower_bpm: 113, upper_bpm: 132 }, 'bpm')).toBe(' · 113\u2013132 bpm')
    expect(zoneRange({ lower_bpm: 192, upper_bpm: null }, 'bpm')).toBe(' · 192+ bpm')
  })

  it('writes nothing for a zone whose lower bound the file did not give', () => {
    expect(zoneRange({ lower_bpm: null, upper_bpm: 94 }, 'bpm')).toBe('')
  })
})
