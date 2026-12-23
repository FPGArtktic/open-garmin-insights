/**
 * Draws one frame of a route video, or the still image, on a 2D canvas.
 *
 * Everything it needs is passed in: colours already resolved from the design tokens (a canvas
 * cannot read `var(--...)`), words already translated and figures already formatted. So this
 * module knows nothing about the language, the unit system or the theme, and the same inputs
 * always draw the same frame.
 */

import type { Track } from './geometry'
import { toScreen, type Frame, type Layout, type Rect } from './scene'

export type Palette = {
  /** The panels around the map. */
  background: string
  /** The map's own ground: there are no tiles, so it is a plain colour. */
  ground: string
  text: string
  muted: string
  /** The route still ahead of the marker. */
  ahead: string
  /** The trail behind the marker, and the marker: the sport's colour. */
  sport: string
}

/** One figure in the panel. `value` and `unit` arrive formatted for the interface's locale. */
export type Figure = { label: string; value: string; unit: string }

export type Words = {
  title: string
  date: string
  figures: (frame: Frame) => Figure[]
}

export const FONT_SANS = '"IBM Plex Sans"'
export const FONT_MONO = '"IBM Plex Mono"'

/** The faces a frame uses, as `document.fonts.load` must be asked for them before drawing. */
export function fontsUsed(layout: Layout): string[] {
  const u = unit(layout)
  return [
    `600 ${Math.round(44 * u)}px ${FONT_SANS}`,
    `400 ${Math.round(32 * u)}px ${FONT_SANS}`,
    `400 ${Math.round(72 * u)}px ${FONT_MONO}`,
  ]
}

/** Pixels per design pixel: every size below is written for a 1080 px short side. */
function unit(layout: Layout): number {
  return Math.min(layout.width, layout.height) / 1080
}

export function drawFrame(
  context: CanvasRenderingContext2D,
  layout: Layout,
  track: Track,
  frame: Frame,
  palette: Palette,
  words: Words,
): void {
  const u = unit(layout)
  context.save()
  context.fillStyle = palette.background
  context.fillRect(0, 0, layout.width, layout.height)
  drawMap(context, layout.map, track, frame, palette, u)
  drawHeader(context, layout.header, palette, words, u)
  drawFigures(context, layout, palette, words.figures(frame), u)
  context.restore()
}

function drawMap(
  context: CanvasRenderingContext2D,
  map: Rect,
  track: Track,
  frame: Frame,
  palette: Palette,
  u: number,
): void {
  context.save()
  context.beginPath()
  context.rect(map.left, map.top, map.width, map.height)
  context.clip()
  context.fillStyle = palette.ground
  context.fillRect(map.left, map.top, map.width, map.height)
  context.lineCap = 'round'
  context.lineJoin = 'round'
  const at = (x: number, y: number) => toScreen(frame.camera, map, x, y)

  // The whole route, faint: what is still ahead. Each stretch on its own, never joined.
  context.strokeStyle = palette.ahead
  context.fillStyle = palette.ahead
  context.lineWidth = 10 * u
  for (const stretch of track.stretches) stroke(context, stretch.map((p) => at(p.x, p.y)), 5 * u)

  // The trail: every stretch already passed, and the current one up to the marker.
  context.strokeStyle = palette.sport
  context.fillStyle = palette.sport
  context.lineWidth = 12 * u
  track.stretches.forEach((stretch, s) => {
    if (s > frame.place.stretch) return
    const passed = s < frame.place.stretch ? stretch : stretch.filter((p) => p.along <= frame.along)
    const points = passed.map((p) => at(p.x, p.y))
    if (s === frame.place.stretch) points.push(at(frame.place.x, frame.place.y))
    stroke(context, points, 6 * u)
  })

  drawMarker(context, at(frame.place.x, frame.place.y), frame.place.heading, palette, u)
  context.restore()
}

/** A polyline, or a dot when it is a single point. */
function stroke(context: CanvasRenderingContext2D, points: [number, number][], dot: number): void {
  const [first, ...rest] = points
  if (!first) return
  if (rest.length === 0) {
    context.beginPath()
    context.arc(first[0], first[1], dot, 0, 2 * Math.PI)
    context.fill()
    return
  }
  context.beginPath()
  context.moveTo(first[0], first[1])
  for (const [x, y] of rest) context.lineTo(x, y)
  context.stroke()
}

/** A pointer, its tip in the direction of travel, outlined in the ground colour so it reads over the trail. */
function drawMarker(
  context: CanvasRenderingContext2D,
  [x, y]: [number, number],
  heading: number,
  palette: Palette,
  u: number,
): void {
  const r = 30 * u
  context.save()
  context.translate(x, y)
  // The shape below points up (towards -y); turn it so it points along the heading.
  context.rotate(heading + Math.PI / 2)
  context.beginPath()
  context.moveTo(0, -r)
  context.lineTo(0.75 * r, 0.85 * r)
  context.lineTo(0, 0.45 * r)
  context.lineTo(-0.75 * r, 0.85 * r)
  context.closePath()
  context.lineJoin = 'round'
  context.lineWidth = 6 * u
  context.strokeStyle = palette.ground
  context.stroke()
  context.fillStyle = palette.sport
  context.fill()
  context.restore()
}

function drawHeader(
  context: CanvasRenderingContext2D,
  header: Rect,
  palette: Palette,
  words: Words,
  u: number,
): void {
  const left = header.left + 64 * u
  context.textBaseline = 'alphabetic'
  context.textAlign = 'left'
  context.fillStyle = palette.text
  context.font = `600 ${Math.round(44 * u)}px ${FONT_SANS}`
  const middle = header.top + header.height / 2
  context.fillText(words.title, left, middle - 4 * u, header.width - 128 * u)
  context.fillStyle = palette.muted
  context.font = `400 ${Math.round(32 * u)}px ${FONT_SANS}`
  context.fillText(words.date, left, middle + 44 * u, header.width - 128 * u)
}

function drawFigures(
  context: CanvasRenderingContext2D,
  layout: Layout,
  palette: Palette,
  figures: Figure[],
  u: number,
): void {
  const { stats, columns } = layout
  const rows = Math.max(1, Math.ceil(figures.length / columns))
  const cellWidth = stats.width / columns
  // One figure is a label over a value: ink from about 30u to 150u below its row's top. The rows
  // are spaced at most 150u apart and the block they make is centred in the figures' area, so
  // the margin under the last row is the margin over the first whatever the count.
  const pitch = Math.min(stats.height / rows, 150 * u)
  const ink = (rows - 1) * pitch + 120 * u
  const first = stats.top + (stats.height - ink) / 2 - 30 * u
  figures.forEach((figure, i) => {
    const column = i % columns
    const row = Math.floor(i / columns)
    const left = stats.left + column * cellWidth + 64 * u
    const top = first + row * pitch
    const room = cellWidth - 96 * u
    context.textAlign = 'left'
    context.textBaseline = 'alphabetic'
    context.fillStyle = palette.muted
    context.font = `400 ${Math.round(32 * u)}px ${FONT_SANS}`
    context.fillText(figure.label, left, top + 56 * u, room)
    context.fillStyle = palette.text
    context.font = `400 ${Math.round(72 * u)}px ${FONT_MONO}`
    const value = figure.value
    context.fillText(value, left, top + 136 * u, room)
    const width = Math.min(context.measureText(value).width, room)
    if (figure.unit) {
      context.fillStyle = palette.muted
      context.font = `400 ${Math.round(32 * u)}px ${FONT_SANS}`
      context.fillText(figure.unit, left + width + 12 * u, top + 136 * u)
    }
  })
}
