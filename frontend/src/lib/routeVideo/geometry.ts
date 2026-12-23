/**
 * The route as a path a marker can travel: projected, split into its unbroken stretches, and
 * measured along its length so a frame can ask "where is the marker at this fraction of the way".
 *
 * Pure functions over the route endpoint's answer (ADR 0028). Nothing here draws, and nothing
 * here adds up a figure: the counters are the server's, interpolated between the points it sent.
 */

import type { RouteAnswer } from '../api'

/** Web Mercator on the unit square, x growing east and y growing south: the map's projection. */
export function project(latitude: number, longitude: number): [number, number] {
  const phi = (latitude * Math.PI) / 180
  return [(longitude + 180) / 360, (1 - Math.log(Math.tan(phi) + 1 / Math.cos(phi)) / Math.PI) / 2]
}

/** One projected unit is this many metres at the equator; a metre shrinks with 1 / cos(latitude). */
export const EQUATOR_M = 40_075_016.686

/** What had been covered when the athlete was at a point, as the server counted it. */
export type Counters = {
  elapsed_s: number
  distance_m: number | null
  moving_s: number | null
  ascent_m: number | null
}

export type TrackPoint = Counters & {
  x: number
  y: number
  /** Projected length travelled along the visible stretches up to here; gaps add nothing. */
  along: number
}

export type Track = {
  /** Each unbroken stretch, in order, each with at least one point. */
  stretches: TrackPoint[][]
  /** The sum of the stretches' lengths: the distance the marker travels in projected units. */
  length: number
  /** Metres per projected unit at the route's latitude, for sizing a view in metres. */
  metresPerUnit: number
  /** The projected box around every point. */
  bounds: { minX: number; minY: number; maxX: number; maxY: number }
}

/** Where the marker is: its stretch, its position, its heading and the counters there. */
export type Place = {
  stretch: number
  x: number
  y: number
  /** Radians in projected space, 0 pointing east, growing towards south (clockwise on screen). */
  heading: number
  counters: Counters
}

/** Build the track from the endpoint's parallel lists. `null` when no point was sent. */
export function buildTrack(answer: RouteAnswer): Track | null {
  const t = answer.track
  const stretches: TrackPoint[][] = []
  let current: TrackPoint[] = []
  let currentSegment: number | null = null
  let along = 0
  let latitudeSum = 0
  let count = 0
  t.latitude_deg.forEach((latitude, i) => {
    const longitude = t.longitude_deg[i]
    const segment = t.segment[i]
    const elapsed = t.elapsed_s[i]
    if (longitude === undefined || segment === undefined || elapsed === undefined) return
    const [x, y] = project(latitude, longitude)
    if (segment !== currentSegment) {
      if (current.length > 0) stretches.push(current)
      current = []
      currentSegment = segment
    } else {
      const previous = current[current.length - 1]
      if (previous) along += Math.hypot(x - previous.x, y - previous.y)
    }
    current.push({
      x,
      y,
      along,
      elapsed_s: elapsed,
      distance_m: t.distance_m[i] ?? null,
      moving_s: t.moving_s[i] ?? null,
      ascent_m: t.ascent_m[i] ?? null,
    })
    latitudeSum += latitude
    count += 1
  })
  if (current.length > 0) stretches.push(current)
  if (count === 0) return null
  const all = stretches.flat()
  const xs = all.map((p) => p.x)
  const ys = all.map((p) => p.y)
  const latitude = latitudeSum / count
  return {
    stretches,
    length: along,
    metresPerUnit: EQUATOR_M * Math.cos((latitude * Math.PI) / 180),
    bounds: { minX: Math.min(...xs), minY: Math.min(...ys), maxX: Math.max(...xs), maxY: Math.max(...ys) },
  }
}

function lerp(a: number, b: number, f: number): number {
  return a + (b - a) * f
}

/** A counter between two points; one side missing gives the other, both missing gives none. */
function between(a: number | null, b: number | null, f: number): number | null {
  if (a === null) return b
  if (b === null) return a
  return lerp(a, b, f)
}

/**
 * The stretch that holds *along*. At the exact join of two stretches the earlier one wins, so the
 * marker reaches the end of a stretch before it appears at the start of the next.
 */
function stretchAt(track: Track, along: number): number {
  const { stretches } = track
  for (let s = 0; s < stretches.length; s++) {
    const points = stretches[s]
    const last = points?.[points.length - 1]
    if (last && along <= last.along) return s
  }
  return stretches.length - 1
}

/** The position and counters at *along* within stretch *s*, clamped to that stretch's ends. */
function within(track: Track, s: number, along: number): { x: number; y: number; counters: Counters } {
  const points = track.stretches[s] ?? []
  const first = points[0]
  if (!first) throw new Error('empty stretch')
  if (along <= first.along || points.length === 1) {
    return { x: first.x, y: first.y, counters: counters(first) }
  }
  // Binary search for the last point at or before *along*.
  let low = 0
  let high = points.length - 1
  while (low < high) {
    const middle = Math.ceil((low + high) / 2)
    if ((points[middle]?.along ?? Infinity) <= along) low = middle
    else high = middle - 1
  }
  const a = points[low] ?? first
  const b = points[low + 1]
  if (!b) return { x: a.x, y: a.y, counters: counters(a) }
  const span = b.along - a.along
  const f = span > 0 ? (along - a.along) / span : 0
  return {
    x: lerp(a.x, b.x, f),
    y: lerp(a.y, b.y, f),
    counters: {
      elapsed_s: lerp(a.elapsed_s, b.elapsed_s, f),
      distance_m: between(a.distance_m, b.distance_m, f),
      moving_s: between(a.moving_s, b.moving_s, f),
      ascent_m: between(a.ascent_m, b.ascent_m, f),
    },
  }
}

function counters(p: TrackPoint): Counters {
  return { elapsed_s: p.elapsed_s, distance_m: p.distance_m, moving_s: p.moving_s, ascent_m: p.ascent_m }
}

/**
 * Where the marker is after travelling *along* projected units of the visible route.
 *
 * Never between two stretches: the position is inside one of them, and so is the heading, which
 * is taken over a short window clamped to that stretch so a gap never turns the marker towards
 * the place it hides.
 */
export function placeAt(track: Track, along: number): Place {
  const clamped = Math.min(Math.max(along, 0), track.length)
  const s = stretchAt(track, clamped)
  const here = within(track, s, clamped)
  const points = track.stretches[s] ?? []
  const start = points[0]?.along ?? 0
  const end = points[points.length - 1]?.along ?? 0
  const window = Math.max(track.length * 0.01, 1e-12)
  const behind = within(track, s, Math.max(start, clamped - window))
  const ahead = within(track, s, Math.min(end, clamped + window))
  const dx = ahead.x - behind.x
  const dy = ahead.y - behind.y
  return {
    stretch: s,
    x: here.x,
    y: here.y,
    heading: dx === 0 && dy === 0 ? -Math.PI / 2 : Math.atan2(dy, dx),
    counters: here.counters,
  }
}
