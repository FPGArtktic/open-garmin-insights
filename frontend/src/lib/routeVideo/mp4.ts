/**
 * Wraps encoded H.264 frames in an MP4 file: `ftyp`, then `moov`, then `mdat`, one video track
 * at a constant frame rate (ADR 0028).
 *
 * Exactly that one case, and deliberately not a general muxer: no audio, no edit list, no
 * composition offsets (the caller refuses frames that arrive out of order), one chunk holding
 * every sample. `moov` comes before `mdat` so a player can start before it has read the whole
 * file. Every time field is zero, so the same frames always give the same file.
 */

export type Sample = { data: Uint8Array; key: boolean }

export type Mp4Input = {
  width: number
  height: number
  fps: number
  /** The `avcC` record, as `VideoEncoder` gives it in `decoderConfig.description`. */
  description: Uint8Array
  samples: Sample[]
}

/** Ticks per second on the track: the MPEG convention, which divides evenly by 30 and 25. */
const TRACK_TIMESCALE = 90_000
const MOVIE_TIMESCALE = 1_000

function ascii(text: string): Uint8Array {
  return Uint8Array.from(text, (c) => c.charCodeAt(0))
}

function u8(value: number): Uint8Array {
  return Uint8Array.of(value & 0xff)
}

function u16(value: number): Uint8Array {
  const out = new Uint8Array(2)
  new DataView(out.buffer).setUint16(0, value)
  return out
}

function u24(value: number): Uint8Array {
  return Uint8Array.of((value >>> 16) & 0xff, (value >>> 8) & 0xff, value & 0xff)
}

function u32(...values: number[]): Uint8Array {
  const out = new Uint8Array(4 * values.length)
  const view = new DataView(out.buffer)
  values.forEach((value, i) => view.setUint32(4 * i, value >>> 0))
  return out
}

function zeros(count: number): Uint8Array {
  return new Uint8Array(count)
}

function concat(parts: Uint8Array[]): Uint8Array {
  const out = new Uint8Array(parts.reduce((sum, part) => sum + part.length, 0))
  let offset = 0
  for (const part of parts) {
    out.set(part, offset)
    offset += part.length
  }
  return out
}

function box(type: string, ...parts: Uint8Array[]): Uint8Array {
  const body = concat(parts)
  return concat([u32(8 + body.length), ascii(type), body])
}

function fullBox(type: string, version: number, flags: number, ...parts: Uint8Array[]): Uint8Array {
  return box(type, u8(version), u24(flags), ...parts)
}

/** The identity transform, in the 16.16 and 2.30 fixed point the format uses. */
const MATRIX = u32(0x00010000, 0, 0, 0, 0x00010000, 0, 0, 0, 0x40000000)

function moov(input: Mp4Input, chunkOffset: number): Uint8Array {
  const { width, height, fps, description, samples } = input
  const delta = TRACK_TIMESCALE / fps
  const count = samples.length
  const trackDuration = count * delta
  const movieDuration = Math.round((count * MOVIE_TIMESCALE) / fps)
  const keys = samples.flatMap((sample, i) => (sample.key ? [i + 1] : []))

  const mvhd = fullBox(
    'mvhd', 0, 0,
    u32(0, 0, MOVIE_TIMESCALE, movieDuration, 0x00010000),
    u16(0x0100), zeros(2), zeros(8), MATRIX, zeros(24), u32(2),
  )
  const tkhd = fullBox(
    'tkhd', 0, 0x000003,
    u32(0, 0, 1, 0, movieDuration), zeros(8),
    u16(0), u16(0), u16(0), zeros(2), MATRIX,
    u32(width * 0x10000, height * 0x10000),
  )
  // 'und': three letters, five bits each, as the language field packs them.
  const mdhd = fullBox('mdhd', 0, 0, u32(0, 0, TRACK_TIMESCALE, trackDuration), u16(0x55c4), u16(0))
  const hdlr = fullBox('hdlr', 0, 0, u32(0), ascii('vide'), zeros(12), ascii('VideoHandler'), zeros(1))
  const vmhd = fullBox('vmhd', 0, 1, zeros(8))
  const dinf = box('dinf', fullBox('dref', 0, 0, u32(1), fullBox('url ', 0, 1)))
  const avc1 = box(
    'avc1',
    zeros(6), u16(1), zeros(16),
    u16(width), u16(height),
    u32(0x00480000, 0x00480000, 0), u16(1), zeros(32), u16(0x0018), u16(0xffff),
    box('avcC', description),
  )
  const stbl = box(
    'stbl',
    fullBox('stsd', 0, 0, u32(1), avc1),
    fullBox('stts', 0, 0, u32(1, count, delta)),
    fullBox('stss', 0, 0, u32(keys.length, ...keys)),
    fullBox('stsc', 0, 0, u32(1, 1, count, 1)),
    fullBox('stsz', 0, 0, u32(0, count, ...samples.map((sample) => sample.data.length))),
    fullBox('stco', 0, 0, u32(1, chunkOffset)),
  )
  const minf = box('minf', vmhd, dinf, stbl)
  const mdia = box('mdia', mdhd, hdlr, minf)
  return box('moov', mvhd, box('trak', tkhd, mdia))
}

/**
 * The file, as the parts a `Blob` is made of: the boxes before the samples, then each sample as
 * it was encoded, so a long video is not copied into one array a second time.
 */
export function mp4Parts(input: Mp4Input): Uint8Array[] {
  if (input.samples.length === 0) throw new Error('no samples')
  if (!Number.isInteger(TRACK_TIMESCALE / input.fps)) throw new Error('unsupported frame rate')
  const ftyp = box('ftyp', ascii('isom'), u32(0x200), ascii('isom'), ascii('iso2'), ascii('avc1'), ascii('mp41'))
  // The offset does not change the size of `moov`, so measure it once with a placeholder.
  const placeholder = moov(input, 0)
  const offset = ftyp.length + placeholder.length + 8
  const payload = input.samples.reduce((sum, sample) => sum + sample.data.length, 0)
  const mdatHeader = concat([u32(8 + payload), ascii('mdat')])
  return [ftyp, moov(input, offset), mdatHeader, ...input.samples.map((sample) => sample.data)]
}
