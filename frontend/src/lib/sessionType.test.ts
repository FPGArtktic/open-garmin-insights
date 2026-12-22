/**
 * Which sentence explains a session type, and which stored figures go into it. The figures come
 * from the backend; what can go wrong here is choosing the wrong sentence or quietly dropping a
 * figure, so that is what is checked.
 */

import { describe, expect, it } from 'vitest'

import type { SessionTypeAnswer } from './api'
import { basis, explain } from './sessionType'

function answer(overrides: Partial<SessionTypeAnswer>): SessionTypeAnswer {
  return {
    activity_id: 'a',
    sport: 'running',
    local_date: '2026-06-01',
    name: null,
    session_type: 'easy',
    rules_type: 'easy',
    override_type: null,
    rule: 'below_usual_effort',
    features: {
      intensity: 'speed',
      moving_s: 2400,
      mean_hr_bpm: 140,
      hr_coverage: 0.98,
    },
    thresholds: { hr_fast: 152, duration_median_s: 2200 },
    window_first_day: '2026-03-10',
    window_last_day: '2026-05-30',
    window_sessions: 14,
    classifier_version: 1,
    window_days: 90,
    min_sessions: 5,
    ...overrides,
  }
}

describe('explain', () => {
  it('describes a set with its count, distance, pace and recovery', () => {
    const found = explain(
      answer({
        session_type: 'intervals',
        rule: 'work_segments',
        features: {
          intensity: 'speed',
          segments: 8,
          segment_m: 402,
          segment_speed_mps: 4.08,
          recovery_s: 120,
        },
      }),
    )
    expect(found?.key).toBe('workSegments')
    expect(found?.figures).toEqual({
      count: { kind: 'count', value: 8 },
      distance: { kind: 'distance', value: 402 },
      rate: { kind: 'rate', value: 4.08 },
      recovery: { kind: 'duration', value: 120 },
    })
  })

  it('never states a paddle block by its speed, which followed the water', () => {
    const found = explain(
      answer({
        sport: 'kayaking',
        rule: 'sustained_fast',
        features: {
          intensity: 'heart_rate',
          block_s: 2400,
          block_hr_bpm: 129,
          block_speed_mps: 2.1,
        },
      }),
    )
    expect(found?.key).toBe('sustainedFastHeart')
    expect(found?.figures.rate).toBeUndefined()
    expect(found?.figures.hr).toEqual({ kind: 'bpm', value: 129 })
  })

  it('says a block without a heart rate by its pace alone, rather than as "null bpm"', () => {
    const found = explain(
      answer({
        rule: 'sustained_faster',
        features: {
          intensity: 'speed',
          block_s: 1200,
          block_hr_bpm: null,
          block_speed_mps: 3.4,
        },
      }),
    )
    expect(found?.key).toBe('sustainedFasterPace')
    expect(found?.figures.hr).toBeUndefined()
  })

  it("names the heart rate against the athlete's hard level when both were recorded", () => {
    expect(explain(answer({}))?.key).toBe('belowUsualEffort')
    expect(explain(answer({ features: { intensity: 'speed', moving_s: 2400 } }))?.key).toBe(
      'belowUsualEffortSpeed',
    )
  })

  it('does not credit the heart rate when too little of it was recorded for the rules to use', () => {
    const patchy = {
      intensity: 'speed',
      moving_s: 2400,
      mean_hr_bpm: 140,
      hr_coverage: 0.3,
    }
    expect(explain(answer({ features: patchy }))?.key).toBe('belowUsualEffortSpeed')
    expect(explain(answer({ rule: 'short_and_low', features: patchy }))?.key).toBe(
      'shortAndLowSpeed',
    )
  })

  it('gives the count of earlier sessions and how many are needed', () => {
    const found = explain(
      answer({
        session_type: 'unclassified',
        rule: 'no_history',
        features: { intensity: 'speed', sessions: 3, needed: 5 },
      }),
    )
    expect(found?.key).toBe('noHistory')
    expect(found?.figures.count?.value).toBe(3)
    expect(found?.figures.needed?.value).toBe(5)
    expect(found?.figures.days?.value).toBe(90)
  })

  it('has nothing to explain when only the athlete ever typed the session', () => {
    expect(explain(answer({ rule: null, rules_type: null, override_type: 'race' }))).toBeNull()
  })

  it('chooses no sentence rather than one with a figure missing', () => {
    expect(explain(answer({ rule: 'long_duration', thresholds: {} }))).toBeNull()
  })
})

describe('basis', () => {
  it('names the sessions the levels came from', () => {
    const found = basis(answer({}))
    expect(found?.figures.count?.value).toBe(14)
    expect(found?.figures.first?.value).toBe('2026-03-10')
  })

  it('claims no comparison for a session that was never compared', () => {
    expect(
      basis(
        answer({
          rule: 'too_short',
          window_sessions: 0,
          window_first_day: null,
        }),
      ),
    ).toBeNull()
    expect(basis(answer({ rule: 'no_history', window_sessions: 3 }))).toBeNull()
  })
})
