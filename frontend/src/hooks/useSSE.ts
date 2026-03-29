import { useEffect, useRef } from 'react'
import type { SSEEvent } from '../types'

export function useSSE(
  url: string | null,
  onEvent: (event: SSEEvent) => void,
  enabled: boolean = true
) {
  const onEventRef = useRef(onEvent)
  onEventRef.current = onEvent

  useEffect(() => {
    if (!url || !enabled) return

    const es = new EventSource(url)

    es.onmessage = (e) => {
      try {
        const event = JSON.parse(e.data) as SSEEvent
        onEventRef.current(event)
      } catch {
        // ignore malformed events
      }
    }

    es.onerror = () => {
      es.close()
    }

    return () => {
      es.close()
    }
  }, [url, enabled])
}
