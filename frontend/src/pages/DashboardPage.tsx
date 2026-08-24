import { useEffect, useState } from 'react'
import { api, ApiError } from '../api/client'
import type { SystemSnapshot, TargetStatus } from '../types/api'
import { ChartLegend, LineChart } from '../components/LineChart'
import { Card, ErrorBox, Gauge, Loading, StatusDot } from '../components/ui'
import type { MetricPoint } from '../types/api'
import { formatBytesPerSecond, formatMs, formatTimestamp, formatUptime, toSeries } from '../lib/format'
import { useWebSocket } from '../hooks/useWebSocket'

interface AlertSummary {
  created: { id: number; severity: string; title: string }[]
  resolved: { id: number; title: string }[]
}

export function DashboardPage() {
  const [snapshot, setSnapshot] = useState<SystemSnapshot | null>(null)
  const [targets, setTargets] = useState<TargetStatus[]>([])
  const [history, setHistory] = useState<MetricPoint[]>([])
  const [recentAlerts, setRecentAlerts] = useState<AlertSummary['created']>([])
  const [error, setError] = useState<string | null>(null)
  const { status, lastEvent } = useWebSocket()

  useEffect(() => {
    let cancelled = false
    let inFlight = false
    const loadAll = async () => {
      if (inFlight) return // a slow response must never overlap the next tick
      inFlight = true
      try {
        const [latest, targetList, metricHistory] = await Promise.all([
          api.getSystemLatest().catch(() => null),
          api.listTargets(),
          api.getMetricsHistory(60, 300),
        ])
        if (cancelled) return
        if (latest) setSnapshot(latest)
        setTargets(targetList)
        setHistory(metricHistory.points)
        setError(null)
      } catch (err) {
        if (!cancelled) setError(err instanceof ApiError ? err.message : String(err))
      } finally {
        inFlight = false
      }
    }
    loadAll()
    const timer = window.setInterval(loadAll, 10000)
    return () => {
      cancelled = true
      window.clearInterval(timer)
    }
  }, [])

  useEffect(() => {
    api.listAlerts({ status: 'active', limit: 8 }).then((items) => {
      setRecentAlerts(items.map((item) => ({ id: item.id, severity: item.severity, title: item.title })))
    }).catch(() => undefined)
  }, [])

  // Realtime updates pushed over /ws — no page reload needed.
  useEffect(() => {
    if (!lastEvent) return
    if (lastEvent.type === 'metrics') {
      setSnapshot(lastEvent.data as SystemSnapshot)
      setHistory((previous) => [...previous.slice(-299), lastEvent.data as unknown as MetricPoint])
    } else if (lastEvent.type === 'targets') {
      setTargets(lastEvent.data as TargetStatus[])
    } else if (lastEvent.type === 'alerts') {
      const payload = lastEvent.data as AlertSummary
      if (payload.created.length > 0 || payload.resolved.length > 0) {
        setRecentAlerts((previous) => [...payload.created, ...previous].slice(0, 8))
      }
    }
  }, [lastEvent])

  if (error) return <ErrorBox message={error} />
  if (!snapshot) return <Loading />

  const onlineCount = targets.filter((target) => target.enabled && target.online === true).length
  const offlineCount = targets.filter((target) => target.enabled && target.online === false).length

  const cpuSeries = [{ name: 'CPU %', color: '#22d3ee', points: toSeries(history, (point) => point.cpu_total) }]
  const ramSeries = [{ name: 'RAM %', color: '#a78bfa', points: toSeries(history, (point) => point.ram_percent) }]
  const trafficSeries = [
    { name: 'Download', color: '#34d399', points: toSeries(history, (point) => point.download_bps / 1024) },
    { name: 'Upload', color: '#fbbf24', points: toSeries(history, (point) => point.upload_bps / 1024) },
  ]

  return (
    <section>
      <h1>Dashboard</h1>
      <div className="grid-cards">
        <Card title="CPU" tone={snapshot.cpu_total > 85 ? 'warn' : 'ok'} value={`${snapshot.cpu_total.toFixed(1)}%`} sub={`${snapshot.cpu_per_core.length} núcleos`} />
        <Card title="RAM" tone={snapshot.ram_percent > 85 ? 'warn' : 'ok'} value={`${snapshot.ram_percent.toFixed(1)}%`} sub={`${(snapshot.ram_used_mb / 1024).toFixed(1)} GB usados`} />
        <Card title="Disco" tone={snapshot.disk_free_gb < 5 ? 'bad' : 'ok'} value={`${snapshot.disk_percent.toFixed(0)}% usado`} sub={`${snapshot.disk_free_gb.toFixed(1)} GB livres`} />
        <Card title="Download" value={formatBytesPerSecond(snapshot.download_bps)} sub="taxa atual" />
        <Card title="Upload" value={formatBytesPerSecond(snapshot.upload_bps)} sub="taxa atual" />
        <Card title="Uptime" value={formatUptime(snapshot.uptime_seconds)} sub={`último ciclo ${formatTimestamp(snapshot.ts)}`} />
        <Card
          title="Destinos"
          value={`${onlineCount} online / ${offlineCount} offline`}
          sub={<span className="inline-list">{targets.filter((t) => t.enabled).slice(0, 4).map((t) => (
            <StatusDot key={t.id} ok={t.online} />
          ))}</span>}
        />
        <Card title="Processos" value={String(snapshot.process_count)} sub="em execução" />
      </div>

      <div className="gauges-row">
        <Gauge percent={snapshot.cpu_total} label="CPU" />
        <Gauge percent={snapshot.ram_percent} label="Memória" />
        <Gauge percent={snapshot.disk_percent} label="Disco" />
      </div>

      <div className="charts-grid">
        <div className="panel">
          <h2>CPU (%)</h2>
          <LineChart series={cpuSeries} unit="%" />
          <ChartLegend series={cpuSeries} />
        </div>
        <div className="panel">
          <h2>Memória (%)</h2>
          <LineChart series={ramSeries} unit="%" />
          <ChartLegend series={ramSeries} />
        </div>
        <div className="panel">
          <h2>Tráfego de rede (KB/s)</h2>
          <LineChart series={trafficSeries} unit="" />
          <ChartLegend series={trafficSeries} />
        </div>
      </div>

      <div className="two-column">
        <div className="panel">
          <h2>Destinos monitorados</h2>
          <table className="table">
            <thead>
              <tr><th>Nome</th><th>Endereço</th><th>Status</th><th>Latência</th><th>Jitter</th><th>Loss</th></tr>
            </thead>
            <tbody>
              {targets.map((target) => (
                <tr key={target.id}>
                  <td>{target.name}</td>
                  <td className="mono">{target.address}</td>
                  <td><StatusDot ok={!target.enabled ? null : target.online} /></td>
                  <td className="mono">{formatMs(target.current_latency_ms)}</td>
                  <td className="mono">{formatMs(target.jitter_ms)}</td>
                  <td className="mono">{target.packet_loss_pct.toFixed(0)}%</td>
                </tr>
              ))}
              {targets.length === 0 && (
                <tr><td colSpan={6}>Nenhum destino cadastrado.</td></tr>
              )}
            </tbody>
          </table>
        </div>
        <div className="panel">
          <h2>Alertas ativos recentes</h2>
          {recentAlerts.length === 0 && <p className="muted">Nenhum alerta ativo. Sistema saudável.</p>}
          <ul className="alert-mini-list">
            {recentAlerts.map((alert) => (
              <li key={alert.id}>
                <strong>{alert.severity}</strong> — {alert.title}
              </li>
            ))}
          </ul>
        </div>
      </div>

      <p className="muted small">Tempo real via WebSocket: {status}</p>
    </section>
  )
}
