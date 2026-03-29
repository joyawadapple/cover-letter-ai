/**
 * Unit tests for hooks/useSSE.ts
 *
 * EventSource is not in jsdom — we mock it with a class that exposes
 * onmessage / onerror and a close() spy so we can fire events manually.
 */

import { renderHook, act } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useSSE } from '../../hooks/useSSE'
import type { SSEEvent } from '../../types'

// ─── EventSource mock ─────────────────────────────────────────────────────────

class MockEventSource {
  static instances: MockEventSource[] = []

  url: string
  onmessage: ((e: { data: string }) => void) | null = null
  onerror: (() => void) | null = null
  close = vi.fn()

  constructor(url: string) {
    this.url = url
    MockEventSource.instances.push(this)
  }

  /** Simulate a server-sent message. */
  emit(data: unknown) {
    this.onmessage?.({ data: JSON.stringify(data) })
  }

  /** Simulate a connection error. */
  triggerError() {
    this.onerror?.()
  }
}

beforeEach(() => {
  MockEventSource.instances = []
  // @ts-expect-error – jsdom lacks EventSource
  globalThis.EventSource = MockEventSource
})

afterEach(() => {
  vi.restoreAllMocks()
})

function getLastInstance(): MockEventSource {
  return MockEventSource.instances[MockEventSource.instances.length - 1]
}

// ─── Tests ───────────────────────────────────────────────────────────────────

describe('useSSE', () => {
  it('opens EventSource when url is provided', () => {
    const onEvent = vi.fn()
    renderHook(() => useSSE('/api/stream', onEvent, true))
    expect(MockEventSource.instances).toHaveLength(1)
    expect(getLastInstance().url).toBe('/api/stream')
  })

  it('does not open EventSource when url is null', () => {
    const onEvent = vi.fn()
    renderHook(() => useSSE(null, onEvent, true))
    expect(MockEventSource.instances).toHaveLength(0)
  })

  it('does not open EventSource when enabled is false', () => {
    const onEvent = vi.fn()
    renderHook(() => useSSE('/api/stream', onEvent, false))
    expect(MockEventSource.instances).toHaveLength(0)
  })

  it('calls onEvent with parsed SSE message', () => {
    const onEvent = vi.fn()
    renderHook(() => useSSE('/api/stream', onEvent, true))

    const event: SSEEvent = { type: 'log', level: 'info', message: 'hello' }
    act(() => {
      getLastInstance().emit(event)
    })

    expect(onEvent).toHaveBeenCalledWith(event)
  })

  it('calls onEvent for each message', () => {
    const onEvent = vi.fn()
    renderHook(() => useSSE('/api/stream', onEvent, true))

    const es = getLastInstance()
    act(() => {
      es.emit({ type: 'log', level: 'info', message: '1' })
      es.emit({ type: 'log', level: 'info', message: '2' })
      es.emit({ type: 'log', level: 'info', message: '3' })
    })

    expect(onEvent).toHaveBeenCalledTimes(3)
  })

  it('ignores malformed (non-JSON) messages', () => {
    const onEvent = vi.fn()
    renderHook(() => useSSE('/api/stream', onEvent, true))

    act(() => {
      getLastInstance().onmessage?.({ data: 'not-valid-json' })
    })

    expect(onEvent).not.toHaveBeenCalled()
  })

  it('closes EventSource on error', () => {
    const onEvent = vi.fn()
    renderHook(() => useSSE('/api/stream', onEvent, true))

    const es = getLastInstance()
    act(() => {
      es.triggerError()
    })

    expect(es.close).toHaveBeenCalled()
  })

  it('closes EventSource on unmount', () => {
    const onEvent = vi.fn()
    const { unmount } = renderHook(() => useSSE('/api/stream', onEvent, true))
    const es = getLastInstance()

    unmount()

    expect(es.close).toHaveBeenCalled()
  })

  it('opens new EventSource when url changes', () => {
    const onEvent = vi.fn()
    const { rerender } = renderHook(
      ({ url }) => useSSE(url, onEvent, true),
      { initialProps: { url: '/api/stream/1' } }
    )

    expect(MockEventSource.instances).toHaveLength(1)

    rerender({ url: '/api/stream/2' })
    expect(MockEventSource.instances).toHaveLength(2)
    expect(getLastInstance().url).toBe('/api/stream/2')
  })

  it('uses latest onEvent callback without reopening connection', () => {
    const onEvent1 = vi.fn()
    const onEvent2 = vi.fn()

    const { rerender } = renderHook(
      ({ cb }) => useSSE('/api/stream', cb, true),
      { initialProps: { cb: onEvent1 } }
    )

    // Update callback — should not close/reopen the EventSource
    rerender({ cb: onEvent2 })
    expect(MockEventSource.instances).toHaveLength(1)

    act(() => {
      getLastInstance().emit({ type: 'log', level: 'info', message: 'after update' })
    })

    // Latest callback is called, old one is not
    expect(onEvent2).toHaveBeenCalled()
    expect(onEvent1).not.toHaveBeenCalled()
  })
})
