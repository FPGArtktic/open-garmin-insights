/**
 * What every frame of a route video shows, decided before anything is drawn: the size and its
 * layout, where the marker is, and where the camera looks.
 *
 * A frame is a pure function of the track, the size and its number; frame *i* is the moment
 * *i / FPS* seconds, never the clock (ADR 0028). The camera path is computed in one pass from
 * frame 0, so the same route and size always give the same frames.
 */

import { placeAt, type Place, type Track } from './geometry'

export type ExportSize = 'portrait' | 'square' | 'landscape'
export const EXPORT_SIZES: readonly ExportSize[] = ['portrait', 'square', 'landscape']

export const FPS = 30
/** The specification's range for a video, in seconds. */
export const DURATIONS_S: readonly number[] = [10, 15, 20, 30]

export const DIMENSIONS: Record<ExportSize, { width: number; height: number }> = {
  portrait: { width: 1080, height: 1920 },
  square: { width: 1080, height: 1080 },
  landscape: { width: 1920, height: 1080 },
}

export type Rect = { left: number; top: number; width: number; height: number }

/** Where the title, the map and the figures go. The map never sits under text. */
export type Layout = {
  width: number
  height: number
  header: Rect
  map: Rect
  stats: Rect
  columns: number
}

export function layoutOf(size: ExportSize): Layout {
  const { width, height } = DIMENSIONS[size]
  if (size === 'portrait') {
    return {
      width,
      height,
      header: { left: 0, top: 0, width, height: 200 },
      map: { left: 0, top: 200, width, height: 1280 },
      stats: { left: 0, top: 1480, width, height: 440 },
      columns: 2,
    }
  }
  if (size === 'square') {
    return {
      width,
      height,
      header: { left: 0, top: 0, width, height: 120 },
      map: { left: 0, top: 120, width, height: 620 },
      stats: { left: 0, top: 740, width, height: 340 },
      columns: 2,
    }
  }
  return {
    width,
    height,
    header: { left: 0, top: 0, width: 640, height: 220 },
    map: { left: 640, top: 0, width: 1280, height: 1080 },
    stats: { left: 0, top: 220, width: 640, height: 860 },
    columns: 1,
  }
}

/** The projected point at the centre of the map, and how many pixels one projected unit takes. */
export type Camera = { x: number; y: number; scale: number }

export type Frame = {
  index: number
  /** How far along the visible route the marker has travelled, in projected units. */
  along: number
  place: Place
  camera: Camera
  /** The last second: the camera draws back and the figures are the activity's own totals. */
  finale: boolean
}

/** Space kept free around the route in the overview, as a share of the map on each side. */
const MARGIN = 0.1
/** The narrowest view, in metres, so a short route or a single point is not magnified absurdly. */
const MIN_SPAN_M = 300
/** While following, the view shows this share of the overview's span. */
const FOLLOW_SHARE = 0.45
/** The follow view never narrows below this many metres across. */
const FOLLOW_MIN_SPAN_M = 500
/** How far ahead the camera looks, as a share of the route, and how much it leans towards it. */
const LOOKAHEAD = 0.08
const LEAN = 0.5
/** How much of the remaining way to its target the camera moves each frame. */
const EASE = 0.1
/** The marker is kept inside this share of the map, measured from the centre to each edge. */
const KEEP_IN = 0.75

/** The camera that shows every visible stretch, with a margin. */
export function overviewCamera(track: Track, map: Rect): Camera {
  const minUnits = MIN_SPAN_M / track.metresPerUnit
  const { minX, minY, maxX, maxY } = track.bounds
  const spanX = Math.max(maxX - minX, minUnits)
  const spanY = Math.max(maxY - minY, minUnits)
  const scale = Math.min(
    (map.width * (1 - 2 * MARGIN)) / spanX,
    (map.height * (1 - 2 * MARGIN)) / spanY,
  )
  return { x: (minX + maxX) / 2, y: (minY + maxY) / 2, scale }
}

function smoothstep(t: number): number {
  const c = Math.min(Math.max(t, 0), 1)
  return c * c * (3 - 2 * c)
}

/** Every frame of a video *seconds* long, or the single frame of the still image when 0. */
export function planFrames(track: Track, size: ExportSize, seconds: number): Frame[] {
  const layout = layoutOf(size)
  const { map } = layout
  const overview = overviewCamera(track, map)
  const end = placeAt(track, track.length)
  if (seconds <= 0) return [{ index: 0, along: track.length, place: end, camera: overview, finale: true }]

  const total = Math.max(2 * FPS, Math.round(seconds * FPS))
  const finale = FPS
  const travel = total - finale
  const narrowest = Math.min(map.width, map.height) / (FOLLOW_MIN_SPAN_M / track.metresPerUnit)
  const followScale = Math.max(overview.scale, Math.min(overview.scale / FOLLOW_SHARE, narrowest))
  const frames: Frame[] = []
  let camera: Camera | null = null
  for (let i = 0; i < travel; i++) {
    const along = travel === 1 ? track.length : (track.length * i) / (travel - 1)
    const place = placeAt(track, along)
    const ahead = placeAt(track, Math.min(track.length, along + LOOKAHEAD * track.length))
    const target = {
      x: place.x + (ahead.x - place.x) * LEAN,
      y: place.y + (ahead.y - place.y) * LEAN,
      scale: followScale,
    }
    camera =
      camera === null
        ? target
        : {
            x: camera.x + (target.x - camera.x) * EASE,
            y: camera.y + (target.y - camera.y) * EASE,
            scale: target.scale,
          }
    camera = keepInView(camera, place, map)
    frames.push({ index: i, along, place, camera, finale: false })
  }
  const from = camera ?? overview
  for (let j = 0; j < finale; j++) {
    const e = smoothstep((j + 1) / finale)
    const scale = Math.exp(Math.log(from.scale) + (Math.log(overview.scale) - Math.log(from.scale)) * e)
    // The last frame is exactly the overview, so it is also exactly the still image.
    const camera =
      j === finale - 1
        ? overview
        : { x: from.x + (overview.x - from.x) * e, y: from.y + (overview.y - from.y) * e, scale }
    frames.push({ index: travel + j, along: track.length, place: end, camera, finale: true })
  }
  return frames
}

/** Move the camera just enough that the marker stays well inside the map. */
function keepInView(camera: Camera, place: Place, map: Rect): Camera {
  const limitX = (map.width / 2) * KEEP_IN
  const limitY = (map.height / 2) * KEEP_IN
  const dx = (place.x - camera.x) * camera.scale
  const dy = (place.y - camera.y) * camera.scale
  return {
    x: Math.abs(dx) > limitX ? place.x - (Math.sign(dx) * limitX) / camera.scale : camera.x,
    y: Math.abs(dy) > limitY ? place.y - (Math.sign(dy) * limitY) / camera.scale : camera.y,
    scale: camera.scale,
  }
}

/** Where a projected point lands on the canvas under *camera*. */
export function toScreen(camera: Camera, map: Rect, x: number, y: number): [number, number] {
  return [
    map.left + map.width / 2 + (x - camera.x) * camera.scale,
    map.top + map.height / 2 + (y - camera.y) * camera.scale,
  ]
}
