import { beforeEach, describe, expect, it } from 'vitest'

import { setLanguage } from './i18n/index.svelte'
import { measureOf, sportColour, sportLabel } from './sport'

beforeEach(() => {
  setLanguage('en')
})

describe('how a sport is measured', () => {
  it('reads a swim per 100, which is neither a pace nor a speed', () => {
    expect(measureOf('swimming')).toBe('swimPace')
  })

  it('reads a run as a pace and a paddle as a speed', () => {
    expect(measureOf('running')).toBe('pace')
    expect(measureOf('walking')).toBe('pace')
    expect(measureOf('hiking')).toBe('pace')
    expect(measureOf('kayaking')).toBe('speed')
    expect(measureOf('cycling')).toBe('speed')
  })

  it('falls back to speed for a sport it has never seen', () => {
    expect(measureOf('snowshoeing')).toBe('speed')
  })
})

describe('sport colour', () => {
  it('reaches the strength token, which needs sub_sport', () => {
    // A gym session's FIT `sport` is `training`. Given the sport alone there is no way to get
    // here, which is why `--sport-strength` was never used by anything.
    expect(sportColour('training', 'strength_training')).toBe('var(--sport-strength)')
  })

  it('still answers for a sport with no sub_sport', () => {
    expect(sportColour('running', null)).toBe('var(--sport-running)')
    expect(sportColour('kayaking')).toBe('var(--sport-kayaking)')
  })

  it('does not promote an unrelated sub_sport', () => {
    expect(sportColour('running', 'trail')).toBe('var(--sport-running)')
    expect(sportColour('training', 'cardio_training')).toBe('var(--sport-other)')
  })
})

describe('sport label', () => {
  it('names one gym session as strength training, not as training', () => {
    expect(sportLabel('training', 'strength_training')).toBe('Strength')
    setLanguage('pl')
    expect(sportLabel('training', 'strength_training')).toBe('Trening siłowy')
  })

  it('keeps the group name when no sub_sport is given, as a list of sports does', () => {
    expect(sportLabel('training')).toBe('Training')
    expect(sportLabel('running', 'trail')).toBe('Running')
  })

  it('writes an unknown sport as the file did', () => {
    expect(sportLabel('stand_up_paddleboarding')).toBe('stand up paddleboarding')
  })
})
