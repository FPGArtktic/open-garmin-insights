/**
 * Turns drawn frames into a file: MP4 through `VideoEncoder` where the browser has it, WebM
 * through `MediaRecorder` where it does not, and PNG for the still image (ADR 0028).
 *
 * Both video paths draw frame by frame and can be cancelled at any frame. Only the MP4 path is
 * independent of the clock: each frame carries its own timestamp, so a slow machine takes longer
 * and produces the same frames at the same times. `MediaRecorder` records as the frames are
 * painted, so that path is paced in real time and the dialog says so.
 */

import { mp4Parts, type Sample } from './mp4'
import { FPS } from './scene'

/** Enough for a sharp line and crisp figures at 1080 px, without a file no one can send. */
const BITRATE = 8_000_000

/**
 * H.264, Constrained Baseline first, level 4.0 and up. Measured: Chromium refuses the level 3.1
 * strings at 1080x1920 and accepts level 4.0, so no single string can be hard-coded.
 *
 * **Baseline first because it has no B-frames.** The MP4 written here carries no composition
 * offsets, so frames must come out of the encoder in the order they are shown. Measured on
 * 2026-12-23 over 300 frames: Firefox's encoder at Main or High reorders 145 of them, and at
 * Baseline none; Chromium reorders none at any profile, and its file at Baseline was the same
 * size as at High (2.88 MB). The others stay as fallbacks for a browser that refuses Baseline at
 * this size; `encodeMp4` still refuses a file whose frames arrive out of order.
 */
const CODECS = [
  'avc1.42e028',
  'avc1.42e032',
  'avc1.420028',
  'avc1.640028',
  'avc1.640032',
  'avc1.4d0028',
  'avc1.4d0032',
]

/** Raised when the person cancels; the dialog treats it as "nothing happened", not as an error. */
export class Cancelled extends Error {
  constructor() {
    super('cancelled')
    this.name = 'Cancelled'
  }
}

/** The first configuration this browser can encode at this size, or `null` for none. */
export async function mp4Config(width: number, height: number): Promise<VideoEncoderConfig | null> {
  if (typeof VideoEncoder === 'undefined' || typeof VideoFrame === 'undefined') return null
  for (const codec of CODECS) {
    const config: VideoEncoderConfig = {
      codec,
      width,
      height,
      bitrate: BITRATE,
      framerate: FPS,
      avc: { format: 'avc' },
    }
    try {
      const answer = await VideoEncoder.isConfigSupported(config)
      if (answer.supported) return config
    } catch {
      // A string this browser does not parse is as good as one it refuses.
    }
  }
  return null
}

/** The WebM type `MediaRecorder` can record here, or `null` when it cannot record WebM at all. */
export function webmType(): string | null {
  if (typeof MediaRecorder === 'undefined') return null
  return (
    ['video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm'].find((type) =>
      MediaRecorder.isTypeSupported(type),
    ) ?? null
  )
}

/**
 * A pause that lets the page repaint and hear a click. A message posted to itself is not
 * throttled the way a timer is, so rendering does not crawl when the tab is in the background.
 */
function breathe(): Promise<void> {
  return new Promise((resolve) => {
    const channel = new MessageChannel()
    channel.port1.onmessage = () => {
      channel.port1.close()
      resolve()
    }
    channel.port2.postMessage(null)
  })
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

export type Progress = (done: number, total: number) => void

/** Draw and encode every frame, then wrap them in an MP4. */
export async function encodeMp4(
  canvas: HTMLCanvasElement,
  config: VideoEncoderConfig,
  frames: number,
  draw: (index: number) => void,
  onProgress: Progress,
  signal: AbortSignal,
): Promise<Blob> {
  const samples: Sample[] = []
  let description: Uint8Array | null = null
  let failure: Error | null = null
  let lastTimestamp = -1
  const encoder = new VideoEncoder({
    output: (chunk, metadata) => {
      const given = metadata?.decoderConfig?.description
      if (given && !description) {
        description = ArrayBuffer.isView(given)
          ? new Uint8Array(given.buffer.slice(given.byteOffset, given.byteOffset + given.byteLength))
          : new Uint8Array(given.slice(0))
      }
      // The file carries no composition offsets, so a frame out of order cannot be written.
      if (chunk.timestamp <= lastTimestamp) failure = new Error('frames_out_of_order')
      lastTimestamp = chunk.timestamp
      const data = new Uint8Array(chunk.byteLength)
      chunk.copyTo(data)
      samples.push({ data, key: chunk.type === 'key' })
    },
    error: (error) => {
      failure = error
    },
  })
  encoder.configure(config)
  try {
    for (let i = 0; i < frames; i++) {
      if (signal.aborted) throw new Cancelled()
      if (failure) throw failure
      draw(i)
      const frame = new VideoFrame(canvas, {
        timestamp: Math.round((i * 1_000_000) / FPS),
        duration: Math.round(1_000_000 / FPS),
      })
      try {
        // A key frame every two seconds, so a player can seek.
        encoder.encode(frame, { keyFrame: i % (2 * FPS) === 0 })
      } finally {
        frame.close()
      }
      onProgress(i + 1, frames)
      while (encoder.encodeQueueSize > 2) await breathe()
      await breathe()
    }
    await encoder.flush()
    if (failure) throw failure
  } finally {
    if (encoder.state !== 'closed') encoder.close()
  }
  if (signal.aborted) throw new Cancelled()
  const avcc: Uint8Array | null = description
  if (!avcc || samples.length !== frames) throw new Error('encoder_incomplete')
  const parts = mp4Parts({ width: canvas.width, height: canvas.height, fps: FPS, description: avcc, samples })
  return new Blob(parts as BlobPart[], { type: 'video/mp4' })
}

/** Record the frames as they are drawn, one every 1/FPS seconds, into a WebM. */
export async function recordWebm(
  canvas: HTMLCanvasElement,
  type: string,
  frames: number,
  draw: (index: number) => void,
  onProgress: Progress,
  signal: AbortSignal,
): Promise<Blob> {
  const stream = canvas.captureStream(0)
  const [track] = stream.getVideoTracks() as CanvasCaptureMediaStreamTrack[]
  if (!track) throw new Error('no_capture')
  // Chromium puts `requestFrame` on the track, as the specification now does; Firefox, measured
  // on 2026-12-23, still has it on the stream, as the specification once did.
  const legacy = stream as MediaStream & { requestFrame?: () => void }
  const requestFrame =
    typeof track.requestFrame === 'function'
      ? () => track.requestFrame()
      : typeof legacy.requestFrame === 'function'
        ? () => legacy.requestFrame?.()
        : null
  if (!requestFrame) throw new Error('no_capture')
  const recorder = new MediaRecorder(stream, { mimeType: type, videoBitsPerSecond: BITRATE })
  const parts: Blob[] = []
  recorder.ondataavailable = (event) => {
    if (event.data.size > 0) parts.push(event.data)
  }
  const stopped = new Promise<void>((resolve) => {
    recorder.onstop = () => resolve()
  })
  draw(0)
  recorder.start()
  const started = performance.now()
  try {
    for (let i = 0; i < frames; i++) {
      if (signal.aborted) throw new Cancelled()
      draw(i)
      requestFrame()
      onProgress(i + 1, frames)
      await sleep(Math.max(0, started + ((i + 1) * 1000) / FPS - performance.now()))
    }
  } finally {
    if (recorder.state !== 'inactive') recorder.stop()
    await stopped
    track.stop()
  }
  if (signal.aborted) throw new Cancelled()
  return new Blob(parts, { type: 'video/webm' })
}

/** The canvas as it stands, as a PNG. */
export function canvasPng(canvas: HTMLCanvasElement): Promise<Blob> {
  return new Promise((resolve, reject) => {
    canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error('png_failed'))), 'image/png')
  })
}
