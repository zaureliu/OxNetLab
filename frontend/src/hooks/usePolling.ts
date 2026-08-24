import { useCallback, useEffect, useState } from 'react'
import { ApiError } from '../api/client'

export interface AsyncState<T> {
  data: T | null
  error: string | null
  loading: boolean
  reload: () => void
}

export function usePolling<T>(fetcher: () => Promise<T>, intervalMs: number, deps: unknown[] = []): AsyncState<T> {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [tick, setTick] = useState(0)

  const reload = useCallback(() => setTick((value) => value + 1), [])

  useEffect(() => {
    let cancelled = false
    let inFlight = false

    const run = async () => {
      if (inFlight) return // a slow response must never overlap the next tick
      inFlight = true
      try {
        const result = await fetcher()
        if (!cancelled) {
          setData(result)
          setError(null)
        }
      } catch (err) {
        if (!cancelled) setError(err instanceof ApiError ? err.message : String(err))
      } finally {
        inFlight = false
        if (!cancelled) setLoading(false)
      }
    }

    run()
    if (intervalMs > 0) {
      const timer = window.setInterval(run, intervalMs)
      return () => {
        cancelled = true
        window.clearInterval(timer)
      }
    }
    return () => {
      cancelled = true
    }
  }, [tick, intervalMs, ...deps])

  return { data, error, loading, reload }
}
