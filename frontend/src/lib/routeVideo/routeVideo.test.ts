import { describe, expect, it } from 'vitest'
import type { RouteAnswer } from '../api'
import { figuresShown, finalAverage, valuesAt } from './figures'
import { buildTrack, placeAt, type Track } from './geometry'
import { mp4Parts, type Sample } from './mp4'
import { FPS, layoutOf, overviewCamera, planFrames, toScreen } from './scene'

/**
 * Two stretches along one parallel, with a gap between them where the server took points out:
 * the first runs east from 21.000 E to 21.010 E, the second from 21.020 E to 21.030 E, a little
 * further south, as a pass by home halfway round would leave it.
 */
function twoStretches(): RouteAnswer {
  const first = Array.from({ length: 11 }, (_, i) => ({ lat: 52.2, lon: 21 + i * 0.001, seg: 0 }))
  const second = Array.from({ length: 11 }, (_, i) => ({ lat: 52.19, lon: 21.02 + i * 0.001, seg: 2 }))
  const rows = [...first, ...second]
  return {
    activity_id: 'a',
    privacy_radius_m: 300,
    positioned_records: 40,
    hidden_records: 18,
    sampled_from: 22,
    segments: 2,
    bounds: null,
    track: {
      latitude_deg: rows.map((r) => r.lat),
      longitude_deg: rows.map((r) => r.lon),
      elapsed_s: rows.map((_, i) => 100 + i * 10),
      altitude_m: rows.map(() => 100),
      distance_m: rows.map((_, i) => 300 + i * 68),
      moving_s: rows.map((_, i) => 90 + i * 10),
      ascent_m: rows.map(() => null),
      segment: rows.map((r) => r.seg),
    },
    totals: { distance_m: 2000, moving_s: 400, ascent_m: null, avg_speed_mps: 4.9 },
  }
}

function track(): Track {
  const built = buildTrack(twoStretches())
  if (!built) throw new Error('no track')
  return built
}

describe('the track', () => {
  it('keeps the stretches apart and adds nothing for the gap between them', () => {
    const t = track()
    expect(t.stretches).toHaveLength(2)
    const lengthOf = (s: number) => {
      const points = t.stretches[s] ?? []
      return (points[points.length - 1]?.along ?? 0) - (points[0]?.along ?? 0)
    }
    expect(t.length).toBeCloseTo(lengthOf(0) + lengthOf(1), 12)
    // The second stretch starts where the first ended along the way, not a gap's length later.
    expect(t.stretches[1]?.[0]?.along).toBeCloseTo(t.stretches[0]?.[10]?.along ?? -1, 12)
  })

  it('never puts the marker between two stretches', () => {
    const t = track()
    const [a, b] = t.stretches
    const yOf = (s: typeof a) => s?.[0]?.y ?? NaN
    for (let i = 0; i <= 1000; i++) {
      const place = placeAt(t, (t.length * i) / 1000)
      const y = place.stretch === 0 ? yOf(a) : yOf(b)
      // Each stretch runs along one parallel, so a point on it has exactly that stretch's y.
      expect(place.y).toBeCloseTo(y, 12)
    }
  })

  it('turns the marker along its own stretch at a gap, not towards the hidden stretch', () => {
    const t = track()
    const end = t.stretches[0]?.[10]?.along ?? 0
    const place = placeAt(t, end)
    expect(place.stretch).toBe(0)
    // East is 0; the next stretch lies to the south-east, which would turn the marker clockwise.
    expect(place.heading).toBeCloseTo(0, 6)
  })

  it('interpolates the server counters and never sums anything of its own', () => {
    const t = track()
    const p0 = t.stretches[0]?.[0]
    const p1 = t.stretches[0]?.[1]
    if (!p0 || !p1) throw new Error('missing points')
    const place = placeAt(t, (p0.along + p1.along) / 2)
    expect(place.counters.distance_m).toBeCloseTo(334, 6)
    expect(place.counters.moving_s).toBeCloseTo(95, 6)
    expect(place.counters.ascent_m).toBeNull()
  })

  it('has nothing to travel when no point was sent', () => {
    const empty = twoStretches()
    for (const key of Object.keys(empty.track) as (keyof RouteAnswer['track'])[]) empty.track[key] = []
    expect(buildTrack(empty)).toBeNull()
  })
})

describe('the frames', () => {
  it('are the same every time they are planned', () => {
    const t = track()
    expect(planFrames(t, 'portrait', 10)).toEqual(planFrames(t, 'portrait', 10))
  })

  it('number the seconds times the rate, the last second drawing back to the whole route', () => {
    const t = track()
    const frames = planFrames(t, 'square', 12)
    expect(frames).toHaveLength(12 * FPS)
    expect(frames.filter((f) => f.finale)).toHaveLength(FPS)
    const last = frames[frames.length - 1]
    expect(last?.camera).toEqual(overviewCamera(t, layoutOf('square').map))
    expect(last?.along).toBe(t.length)
  })

  it('keep the marker on the map in every frame and every size', () => {
    const t = track()
    for (const size of ['portrait', 'square', 'landscape'] as const) {
      const { map } = layoutOf(size)
      for (const frame of planFrames(t, size, 10)) {
        const [x, y] = toScreen(frame.camera, map, frame.place.x, frame.place.y)
        expect(x).toBeGreaterThanOrEqual(map.left)
        expect(x).toBeLessThanOrEqual(map.left + map.width)
        expect(y).toBeGreaterThanOrEqual(map.top)
        expect(y).toBeLessThanOrEqual(map.top + map.height)
      }
    }
  })

  it('move the marker forward and never back', () => {
    const frames = planFrames(track(), 'landscape', 10)
    for (let i = 1; i < frames.length; i++) {
      expect(frames[i]?.along ?? 0).toBeGreaterThanOrEqual(frames[i - 1]?.along ?? 0)
    }
  })

  it('are one finished frame for the still image', () => {
    const t = track()
    const [only, ...rest] = planFrames(t, 'portrait', 0)
    expect(rest).toHaveLength(0)
    expect(only?.finale).toBe(true)
    expect(only?.camera).toEqual(overviewCamera(t, layoutOf('portrait').map))
  })
})

/** The boxes of an ISO base media file, read back without anything from the writer. */
type Box = { type: string; start: number; size: number; body: Uint8Array }

function boxes(data: Uint8Array, from = 0, to = data.length): Box[] {
  const view = new DataView(data.buffer, data.byteOffset, data.byteLength)
  const found: Box[] = []
  let offset = from
  while (offset < to) {
    const size = view.getUint32(offset)
    const type = String.fromCharCode(...data.subarray(offset + 4, offset + 8))
    found.push({ type, start: offset, size, body: data.subarray(offset + 8, offset + size) })
    offset += size
  }
  expect(offset).toBe(to)
  return found
}

function child(parent: Box, type: string, skip = 0): Box {
  const inner = boxes(parent.body.slice(skip))
  const found = inner.find((b) => b.type === type)
  if (!found) throw new Error(`no ${type} in ${parent.type}`)
  return found
}

function u32(body: Uint8Array, at: number): number {
  return new DataView(body.buffer, body.byteOffset, body.byteLength).getUint32(at)
}

describe('the MP4 writer', () => {
  const description = Uint8Array.of(1, 0x64, 0, 0x28, 0xff, 0xe1, 0, 4, 0x67, 0x64, 0, 0x28)
  const samples: Sample[] = Array.from({ length: 90 }, (_, i) => ({
    data: Uint8Array.from({ length: 50 + (i % 7) }, (_, j) => (i * 31 + j) & 0xff),
    key: i % 60 === 0,
  }))
  const file = (() => {
    const parts = mp4Parts({ width: 1080, height: 1920, fps: 30, description, samples })
    const out = new Uint8Array(parts.reduce((n, p) => n + p.length, 0))
    let at = 0
    for (const part of parts) {
      out.set(part, at)
      at += part.length
    }
    return out
  })()

  it('writes ftyp, then moov, then mdat, and nothing else', () => {
    expect(boxes(file).map((b) => b.type)).toEqual(['ftyp', 'moov', 'mdat'])
  })

  it('points the chunk offset at the first sample, and the samples follow in order', () => {
    const [, moov, mdat] = boxes(file)
    if (!moov || !mdat) throw new Error('missing boxes')
    const stbl = child(child(child(child(moov, 'trak'), 'mdia'), 'minf'), 'stbl')
    const stco = child(stbl, 'stco')
    expect(u32(stco.body, 4)).toBe(1)
    const offset = u32(stco.body, 8)
    expect(offset).toBe(mdat.start + 8)
    let at = offset
    for (const sample of samples) {
      expect(file.subarray(at, at + sample.data.length)).toEqual(sample.data)
      at += sample.data.length
    }
    expect(at).toBe(file.length)
  })

  it('lists each size, the key frames, and one duration for every frame', () => {
    const [, moov] = boxes(file)
    if (!moov) throw new Error('no moov')
    const mdia = child(child(moov, 'trak'), 'mdia')
    const stbl = child(child(mdia, 'minf'), 'stbl')
    const stsz = child(stbl, 'stsz')
    expect(u32(stsz.body, 8)).toBe(90)
    samples.forEach((sample, i) => expect(u32(stsz.body, 12 + 4 * i)).toBe(sample.data.length))
    const stss = child(stbl, 'stss')
    expect(u32(stss.body, 4)).toBe(2)
    expect([u32(stss.body, 8), u32(stss.body, 12)]).toEqual([1, 61])
    const stts = child(stbl, 'stts')
    const mdhd = child(mdia, 'mdhd')
    const timescale = u32(mdhd.body, 12)
    expect([u32(stts.body, 4), u32(stts.body, 8), u32(stts.body, 12)]).toEqual([1, 90, timescale / 30])
    expect(u32(mdhd.body, 16)).toBe((90 * timescale) / 30)
    const mvhd = child(moov, 'mvhd')
    expect(u32(mvhd.body, 16)).toBe(3000)
  })

  it('carries the encoder description and the frame size', () => {
    const [, moov] = boxes(file)
    if (!moov) throw new Error('no moov')
    const trak = child(moov, 'trak')
    const tkhd = child(trak, 'tkhd')
    expect([u32(tkhd.body, 76) >>> 16, u32(tkhd.body, 80) >>> 16]).toEqual([1080, 1920])
    const stsd = child(child(child(child(trak, 'mdia'), 'minf'), 'stbl'), 'stsd')
    const avc1 = child(stsd, 'avc1', 8)
    // A visual sample entry is 78 bytes before its child boxes.
    const avcC = child(avc1, 'avcC', 78)
    expect(avcC.body).toEqual(description)
  })

  it('refuses to write a file with no frames', () => {
    expect(() => mp4Parts({ width: 2, height: 2, fps: 30, description, samples: [] })).toThrow()
  })
})

describe('the figures', () => {
  const counters = { elapsed_s: 600, distance_m: 2000, moving_s: 500, ascent_m: 12 }

  it('leave out what the activity does not have, and never put 0 in its place', () => {
    const totals = { distance_m: 5000, moving_s: 0, ascent_m: null, avg_speed_mps: null }
    // No moving time to divide by and no average of its own: there is no average at all.
    expect(finalAverage(totals)).toBeNull()
    expect(figuresShown(totals)).toEqual(['distance', 'moving'])
    expect(valuesAt(totals, counters, true).average).toBeNull()
  })

  it('show every figure for an activity that has them, the climb last', () => {
    const totals = { distance_m: 5000, moving_s: 1250, ascent_m: 40, avg_speed_mps: 4 }
    expect(figuresShown(totals)).toEqual(['distance', 'moving', 'average', 'ascent'])
  })

  it('give an unknown value as unknown at a frame, not as 0', () => {
    const totals = { distance_m: 5000, moving_s: 1250, ascent_m: 40, avg_speed_mps: null }
    const before = { elapsed_s: 0, distance_m: null, moving_s: 0, ascent_m: null }
    const values = valuesAt(totals, before, false)
    expect(values.distance).toBeNull()
    expect(values.average).toBeNull()
    expect(values.ascent).toBeNull()
  })

  it('end the average on the activity own, and reach it smoothly on the way', () => {
    // The watch's average (4.5 m/s) is not distance over moving time (4 m/s): it may have been
    // taken over the timer. The running average is scaled by one constant to finish on it.
    const totals = { distance_m: 5000, moving_s: 1250, ascent_m: 40, avg_speed_mps: 4.5 }
    expect(valuesAt(totals, counters, false).average).toBeCloseTo(4 * (4.5 / 4), 12)
    expect(valuesAt(totals, { ...counters, distance_m: 5000, moving_s: 1250 }, false).average)
      .toBeCloseTo(4.5, 12)
    expect(valuesAt(totals, counters, true)).toEqual({
      distance: 5000,
      moving: 1250,
      average: 4.5,
      ascent: 40,
    })
  })
})
