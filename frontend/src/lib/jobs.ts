/**
 * Following the server's background jobs on its one progress stream, `GET /api/jobs/events`.
 *
 * The one place in the interface that opens that stream, so the rules below are kept once:
 *
 * - **Open it only when there is a job to follow**: after a start was accepted (202), or when a
 *   status answer says a job is running. With nothing running the server answers 204, which an
 *   `EventSource` takes as the end and does not retry.
 * - **Close it on `idle` and on any error.** An `EventSource` reconnects after a stream that ends,
 *   and after a server that has gone away it would retry a dead address for as long as the page
 *   stays open. Either would be polling by another name.
 * - **The last `job` event is never the final word.** A job that ends between the start and the
 *   subscription is not repeated on the stream, which then sends only `idle`. So `onend` always
 *   fires, and the caller reads the status endpoint there.
 *
 * See docs/adr/0019-background-jobs-and-the-progress-stream.md.
 */

import type { JobState } from './api'

export const JOB_EVENTS_URL = '/api/jobs/events'

/** The part of `EventSource` this module uses, so a test can hand it a fake. */
export interface EventSourceLike {
  addEventListener(type: string, listener: (event: MessageEvent) => void): void
  onerror: ((event: Event) => void) | null
  close(): void
}

export interface FollowOptions {
  /** A job's state, every time it changes. */
  onjob: (job: JobState) => void
  /** The stream has ended, for whatever reason. Read the status endpoint for how it ended. */
  onend: () => void
  /** Builds the stream; a test passes a fake. */
  open?: (url: string) => EventSourceLike
}

export interface JobFollower {
  /** Close the stream without calling `onend`: the page is going away. */
  stop(): void
}

export function followJobs(options: FollowOptions): JobFollower {
  const open = options.open ?? ((url: string) => new EventSource(url))
  const source = open(JOB_EVENTS_URL)
  let closed = false

  function close(): boolean {
    if (closed) return false
    closed = true
    source.close()
    return true
  }

  function end(): void {
    if (close()) options.onend()
  }

  source.addEventListener('job', (event) => {
    if (closed) return
    let job: JobState
    try {
      job = JSON.parse(String(event.data)) as JobState
    } catch {
      // A line that is not JSON is not a state to show; the status endpoint will say the rest.
      return
    }
    options.onjob(job)
  })
  source.addEventListener('idle', end)
  // A 204, a refused connection and a server that went away all arrive here.
  source.onerror = end

  return {
    stop() {
      close()
    },
  }
}
