import { useEffect, useRef, useState } from 'react'
import { buildWsUrl } from '../api/client'
import type { WsEvent } from '../types/api'

export type WsStatus = 'connecting' | 'online' | 'offline'

const MAX_BACKOFF_MS = 15000

export function useWebSocket() {
  const [status, setStatus] = useState<WsStatus>('connecting')
  const [lastEvent, setLastEvent] = useState<WsEvent | null>(null)
  const attemptsRef = useRef(0)
  const socketRef = useRef<WebSocket | null>(null)

  useEffect(() => {
    let disposed = false
    let reconnectTimer: number | undefined

    const connect = () => {
      if (disposed) return
      setStatus('connecting')
      try {
        const socket = new WebSocket(buildWsUrl())
        socketRef.current = socket

        socket.onopen = () => {
          attemptsRef.current = 0
          setStatus('online')
        }
        socket.onmessage = (event) => {
          try {
            setLastEvent(JSON.parse(event.data) as WsEvent)
          } catch {
            // ignore malformed frames; next tick will refresh state
          }
        }
        socket.onclose = () => {
          socketRef.current = null
          if (disposed) return
          setStatus('offline')
          const delay = Math.min(MAX_BACKOFF_MS, 1000 * 2 ** attemptsRef.current)
          attemptsRef.current += 1
          reconnectTimer = window.setTimeout(connect, delay)
        }
        socket.onerror = () => socket.close()
      } catch {
        setStatus('offline')
        reconnectTimer = window.setTimeout(connect, 3000)
      }
    }

    connect()
    return () => {
      disposed = true
      if (reconnectTimer !== undefined) window.clearTimeout(reconnectTimer)
      socketRef.current?.close()
    }
  }, [])

  return { status, lastEvent }
}
