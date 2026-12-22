/**
 * The job stream is closed by the page, never left to reconnect. An `EventSource` that is not
 * closed reconnects after a stream that ends and retries a server that has gone away, so each of
 * these is a poll the project rules forbid.
 */

import { describe, expect, it } from 'vitest'

import type { JobState } from './api'
import { followJobs, JOB_EVENTS_URL, type EventSourceLike } from './jobs'

class FakeSource implements EventSourceLike {
  url = ''
  closed = 0
  onerror: ((event: Event) => void) | null = null
  private listeners = new Map<string, ((event: MessageEvent) => void)[]>()

  addEventListener(type: string, listener: (event: MessageEvent) => void): void {
    this.listeners.set(type, [...(this.listeners.get(type) ?? []), listener])
  }

  close(): void {
    this.closed += 1
  }

  emit(type: string, data: string): void {
    for (const listener of this.listeners.get(type) ?? []) {
      listener(new MessageEvent(type, { data }))
    }
  }

  fail(): void {
    this.onerror?.(new Event('error'))
  }
}

const RUNNING: JobState = {
  kind: 'catalogue_import',
  state: 'running',
  started_at: '2026-12-22T18:00:00Z',
  finished_at: null,
  done: 250000,
  total: 4600000,
  code: null,
  result: null,
}

function follow() {
  const source = new FakeSource()
  const jobs: JobState[] = []
  let ends = 0
  const follower = followJobs({
    onjob: (job) => jobs.push(job),
    onend: () => {
      ends += 1
    },
    open: (url) => {
      source.url = url
      return source
    },
  })
  return { source, jobs, follower, ends: () => ends }
}

describe('followJobs', () => {
  it('opens the one job stream', () => {
    const { source } = follow()
    expect(source.url).toBe(JOB_EVENTS_URL)
  })

  it('passes every job state on', () => {
    const { source, jobs } = follow()
    source.emit('job', JSON.stringify(RUNNING))
    source.emit('job', JSON.stringify({ ...RUNNING, done: 500000 }))
    expect(jobs.map((job) => job.done)).toEqual([250000, 500000])
  })

  it('closes on idle and says so once', () => {
    const { source, ends } = follow()
    source.emit('idle', '{}')
    expect(source.closed).toBe(1)
    expect(ends()).toBe(1)
  })

  it('closes on an error rather than letting the browser retry', () => {
    // A 204 with nothing running arrives as an error too.
    const { source, ends } = follow()
    source.fail()
    source.fail()
    expect(source.closed).toBe(1)
    expect(ends()).toBe(1)
  })

  it('ignores whatever arrives after it closed', () => {
    const { source, jobs } = follow()
    source.emit('idle', '{}')
    source.emit('job', JSON.stringify(RUNNING))
    expect(jobs).toEqual([])
  })

  it('skips a line that is not JSON instead of throwing', () => {
    const { source, jobs } = follow()
    source.emit('job', 'not json')
    expect(jobs).toEqual([])
    expect(source.closed).toBe(0)
  })

  it('stops without calling onend when the page goes away', () => {
    const { source, follower, ends } = follow()
    follower.stop()
    source.emit('idle', '{}')
    expect(source.closed).toBe(1)
    expect(ends()).toBe(0)
  })
})
