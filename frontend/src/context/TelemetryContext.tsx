import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { api, ApiError } from '../api/client'
import { useWebSocket, type WsStatus } from '../hooks/useWebSocket'
import { useViewport } from '../hooks/useViewport'
import {
  MAX_EVENTS,
  MAX_METRIC_HISTORY,
  MAX_PING_HISTORY,
  appendBounded,
  asMetricPoint,
  historyLimitForWidth,
  pickPrimaryTarget,
  pingLimitForWidth,
  type SeriesPoint,
} from '../lib/format'
import type { AlertItem, Health, MetricPoint, MonitorEvent, NetworkInfo, SystemSnapshot, TargetStatus } from '../types/api'

export interface TelemetryValue {
  snapshot: SystemSnapshot | null
  network: NetworkInfo | null
  targets: TargetStatus[]
  alerts: AlertItem[]
  history: MetricPoint[]
  latencyHistory: SeriesPoint[]
  jitterHistory: SeriesPoint[]
  lossHistory: SeriesPoint[]
  health: Health | null
  events: MonitorEvent[]
  wsStatus: WsStatus
  error: string | null
  loading: boolean
  reloadTargets: () => void
  reloadAlerts: () => void
}

const TelemetryContext = createContext<TelemetryValue | null>(null)

const EMPTY_HEALTH: Health = {
  status: 'degraded',
  app: 'OxNetLab',
  version: '?',
  database_ok: false,
  collector_running: false,
  last_cycle_ts: null,
  timestamp: '',
  overall: 'UNKNOWN',
  checks: [],
  reasons: [],
  active_alert_count: 0,
}

export function TelemetryProvider({ children }: { children: ReactNode }) {
  const { status, lastEvent } = useWebSocket()
  const { width } = useViewport()
  const [snapshot, setSnapshot] = useState<SystemSnapshot | null>(null)
  const [network, setNetwork] = useState<NetworkInfo | null>(null)
  const [targets, setTargets] = useState<TargetStatus[]>([])
  const [alerts, setAlerts] = useState<AlertItem[]>([])
  const [history, setHistory] = useState<MetricPoint[]>([])
  const [latencyHistory, setLatencyHistory] = useState<SeriesPoint[]>([])
  const [jitterHistory, setJitterHistory] = useState<SeriesPoint[]>([])
  const [lossHistory, setLossHistory] = useState<SeriesPoint[]>([])
  const [health, setHealth] = useState<Health | null>(null)
  const [events, setEvents] = useState<MonitorEvent[]>([])
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const inFlight = useRef(false)
  const prevTargets = useRef<Map<number, boolean | null>>(new Map())
  const eventSeq = useRef(0)

  const pushEvent = useCallback((kind: string, label: string, severity: string, ts?: number) => {
    eventSeq.current += 1
    const entry: MonitorEvent = {
      id: `${eventSeq.current}`,
      ts: ts ?? Date.now() / 1000,
      kind,
      label,
      severity,
    }
    setEvents((previous) => appendBounded(previous, entry, MAX_EVENTS))
  }, [])

  const loadCore = useCallback(async () => {
    if (inFlight.current) return
    inFlight.current = true
    try {
      const [latest, targetList, metricHistory, activeAlerts, healthBody, net] = await Promise.allSettled([
        api.getSystemLatest(),
        api.listTargets(),
        api.getMetricsHistory(30, MAX_METRIC_HISTORY),
        api.listAlerts({ status: 'active', limit: 12 }),
        api.getHealth(),
        api.getNetwork(),
      ])

      let anyOk = false
      if (latest.status === 'fulfilled') {
        setSnapshot(latest.value)
        anyOk = true
      }
      if (targetList.status === 'fulfilled') {
        setTargets(targetList.value)
        anyOk = true
        const primary = pickPrimaryTarget(targetList.value)
        if (primary) {
          const ts = primary.last_check_ts ?? Date.now() / 1000
          if (primary.current_latency_ms != null) {
            setLatencyHistory([{ t: ts, v: primary.current_latency_ms }])
          }
          if (primary.jitter_ms != null) {
            setJitterHistory([{ t: ts, v: primary.jitter_ms }])
          }
          setLossHistory([{ t: ts, v: primary.packet_loss_pct }])
        }
      }
      if (metricHistory.status === 'fulfilled') {
        setHistory(metricHistory.value.points.slice(-MAX_METRIC_HISTORY))
        anyOk = true
      }
      if (activeAlerts.status === 'fulfilled') {
        setAlerts(activeAlerts.value)
        anyOk = true
        if (events.length === 0) {
          setEvents(
            activeAlerts.value.slice(0, MAX_EVENTS).map((alert, index) => ({
              id: `boot-${alert.id}-${index}`,
              ts: new Date(alert.last_seen_at).getTime() / 1000,
              kind: alert.type,
              label: alert.title,
              severity: alert.severity,
            })),
          )
        }
      }
      if (healthBody.status === 'fulfilled') {
        setHealth(healthBody.value)
        anyOk = true
      }
      if (net.status === 'fulfilled') {
        setNetwork(net.value)
        anyOk = true
      }

      if (anyOk) {
        setError(null)
      } else {
        const first = [latest, targetList, metricHistory, activeAlerts, healthBody, net].find(
          (item) => item.status === 'rejected',
        ) as PromiseRejectedResult | undefined
        const reason = first?.reason
        setError(reason instanceof ApiError ? reason.message : String(reason ?? 'Backend inacessível'))
      }
    } finally {
      inFlight.current = false
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadCore()
  }, [loadCore])

  useEffect(() => {
    const intervalMs = status === 'online' ? 20000 : 10000
    const timer = window.setInterval(() => {
      if (status === 'online') {
        if (inFlight.current) return
        void api.getNetwork().then(setNetwork).catch(() => undefined)
        return
      }
      void loadCore()
    }, intervalMs)
    return () => window.clearInterval(timer)
  }, [status, loadCore])

  useEffect(() => {
    if (!lastEvent) return
    if (lastEvent.type === 'metrics') {
      const next = lastEvent.data as SystemSnapshot
      setSnapshot(next)
      setHistory((previous) => {
        const point = asMetricPoint(next)
        if (previous.length > 0 && previous[previous.length - 1].ts === point.ts) return previous
        return appendBounded(previous, point, MAX_METRIC_HISTORY)
      })
    } else if (lastEvent.type === 'targets') {
      const list = lastEvent.data as TargetStatus[]
      setTargets(list)
      for (const target of list) {
        const previous = prevTargets.current.get(target.id)
        if (previous === undefined) {
          prevTargets.current.set(target.id, target.online)
          continue
        }
        if (previous === true && target.online === false) {
          pushEvent('TARGET', `${target.name} OFFLINE`, 'CRITICAL', target.last_check_ts ?? undefined)
        } else if (previous === false && target.online === true) {
          pushEvent('TARGET', `${target.name} RECOVERED`, 'INFO', target.last_check_ts ?? undefined)
        }
        prevTargets.current.set(target.id, target.online)
      }
      const primary = pickPrimaryTarget(list)
      if (primary) {
        const ts = primary.last_check_ts ?? Date.now() / 1000
        if (primary.current_latency_ms != null) {
          setLatencyHistory((previous) =>
            appendBounded(previous, { t: ts, v: primary.current_latency_ms as number }, MAX_PING_HISTORY),
          )
        }
        if (primary.jitter_ms != null) {
          setJitterHistory((previous) =>
            appendBounded(previous, { t: ts, v: primary.jitter_ms as number }, MAX_PING_HISTORY),
          )
        }
        setLossHistory((previous) => appendBounded(previous, { t: ts, v: primary.packet_loss_pct }, MAX_PING_HISTORY))
      }
    } else if (lastEvent.type === 'alerts') {
      const payload = lastEvent.data as { created?: AlertItem[]; resolved?: { id: number; title: string }[] }
      for (const alert of payload.created ?? []) {
        pushEvent(alert.type || 'ALERT', alert.title, alert.severity)
      }
      for (const alert of payload.resolved ?? []) {
        pushEvent('RECOVERED', `${alert.title} recovered`, 'INFO')
      }
      void api.listAlerts({ status: 'active', limit: 12 }).then(setAlerts).catch(() => undefined)
    } else if (lastEvent.type === 'health') {
      const payload = lastEvent.data as Partial<Health> & { last_cycle_ts?: number | null }
      setHealth((previous) => ({
        ...(previous ?? EMPTY_HEALTH),
        overall: payload.overall ?? previous?.overall ?? 'UNKNOWN',
        checks: payload.checks ?? previous?.checks ?? [],
        reasons: payload.reasons ?? previous?.reasons ?? [],
        active_alert_count: payload.active_alert_count ?? previous?.active_alert_count ?? 0,
        last_cycle_ts: payload.last_cycle_ts ?? previous?.last_cycle_ts ?? null,
        collector_running: payload.collector_running ?? previous?.collector_running ?? true,
        database_ok: payload.database_ok ?? previous?.database_ok ?? true,
        status: payload.status ?? previous?.status ?? 'ok',
        app: previous?.app ?? 'OxNetLab',
        version: previous?.version ?? '?',
        timestamp: previous?.timestamp ?? '',
        monitor_mode: payload.monitor_mode ?? previous?.monitor_mode,
      }))
    }
  }, [lastEvent, pushEvent])

  const reloadTargets = useCallback(() => {
    void api.listTargets().then(setTargets).catch(() => undefined)
  }, [])

  const reloadAlerts = useCallback(() => {
    void api.listAlerts({ status: 'active', limit: 12 }).then(setAlerts).catch(() => undefined)
  }, [])

  const metricCap = historyLimitForWidth(width)
  const pingCap = pingLimitForWidth(width)

  const value = useMemo<TelemetryValue>(
    () => ({
      snapshot,
      network,
      targets,
      alerts,
      history: history.slice(-metricCap),
      latencyHistory: latencyHistory.slice(-pingCap),
      jitterHistory: jitterHistory.slice(-pingCap),
      lossHistory: lossHistory.slice(-pingCap),
      health,
      events,
      wsStatus: status,
      error,
      loading,
      reloadTargets,
      reloadAlerts,
    }),
    [
      snapshot,
      network,
      targets,
      alerts,
      history,
      latencyHistory,
      jitterHistory,
      lossHistory,
      health,
      events,
      status,
      error,
      loading,
      reloadTargets,
      reloadAlerts,
      metricCap,
      pingCap,
    ],
  )

  return <TelemetryContext.Provider value={value}>{children}</TelemetryContext.Provider>
}

export function useTelemetry(): TelemetryValue {
  const context = useContext(TelemetryContext)
  if (!context) {
    throw new Error('useTelemetry must be used within TelemetryProvider')
  }
  return context
}
