import { useEffect, useState } from 'react'
import { api, ApiError } from '../api/client'
import type { LatencyPoint, MetricPoint, TargetStatus } from '../types/api'
import { ChartLegend, LineChart } from '../components/LineChart'
import { ErrorBox } from '../components/ui'
import { toSeries } from '../lib/format'

const WINDOWS = [
  { minutes: 15, label: '15 min' },
  { minutes: 60, label: '1 hora' },
  { minutes: 360, label: '6 horas' },
  { minutes: 1440, label: '24 horas' },
]

export function HistoryPage() {
  const [minutes, setMinutes] = useState(60)
  const [metrics, setMetrics] = useState<MetricPoint[]>([])
  const [targets, setTargets] = useState<TargetStatus[]>([])
  const [selectedTargetId, setSelectedTargetId] = useState<number | null>(null)
  const [latencyPoints, setLatencyPoints] = useState<LatencyPoint[]>([])
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.listTargets().then((list) => {
      setTargets(list)
      if (list.length > 0 && selectedTargetId === null) setSelectedTargetId(list[0].id)
    }).catch(() => undefined)
  }, [])

  useEffect(() => {
    let cancelled = false
    let inFlight = false
    const load = async () => {
      if (inFlight) return
      inFlight = true
      try {
        const history = await api.getMetricsHistory(minutes, 400)
        if (!cancelled) {
          setMetrics(history.points)
          setError(null)
        }
      } catch (err) {
        if (!cancelled) setError(err instanceof ApiError ? err.message : String(err))
      } finally {
        inFlight = false
      }
    }
    void load()
    const timer = window.setInterval(() => void load(), 20000)
    return () => {
      cancelled = true
      window.clearInterval(timer)
    }
  }, [minutes])

  useEffect(() => {
    if (selectedTargetId === null) return
    let cancelled = false
    const load = () =>
      api.getTargetHistory(selectedTargetId, minutes)
        .then((payload) => {
          if (!cancelled) setLatencyPoints(payload.points)
        })
        .catch(() => undefined)
    load()
    const timer = window.setInterval(load, 25000)
    return () => {
      cancelled = true
      window.clearInterval(timer)
    }
  }, [selectedTargetId, minutes])

  if (error) return <ErrorBox message={error} />

  const cpuSeries = [{ name: 'CPU %', color: '#4aa3df', points: toSeries(metrics, (p) => p.cpu_total) }]
  const ramSeries = [{ name: 'RAM %', color: '#9b8cff', points: toSeries(metrics, (p) => p.ram_percent) }]
  const trafficSeries = [
    { name: 'Download KB/s', color: '#3ecf8e', points: toSeries(metrics, (p) => p.download_bps / 1024) },
    { name: 'Upload KB/s', color: '#e6a23c', points: toSeries(metrics, (p) => p.upload_bps / 1024) },
  ]
  const latencySeries = [
    { name: 'Latência ms', color: '#d17aa8', points: toSeries(latencyPoints, (p) => p.latency_ms) },
  ]

  return (
    <section>
      <h1>History</h1>

      <div className="filter-bar">
        {WINDOWS.map((option) => (
          <button key={option.minutes} className={minutes === option.minutes ? 'active' : ''} onClick={() => setMinutes(option.minutes)}>
            {option.label}
          </button>
        ))}
      </div>

      <div className="charts-grid">
        <div className="panel">
          <h2>CPU (%)</h2>
          <LineChart series={cpuSeries} unit="%" />
        </div>
        <div className="panel">
          <h2>Memória (%)</h2>
          <LineChart series={ramSeries} unit="%" />
        </div>
        <div className="panel">
          <h2>Tráfego (KB/s)</h2>
          <LineChart series={trafficSeries} />
          <ChartLegend series={trafficSeries} />
        </div>
        <div className="panel">
          <h2>Latência do destino</h2>
          <select value={selectedTargetId ?? ''} onChange={(event) => setSelectedTargetId(Number(event.target.value))}>
            {targets.map((target) => (
              <option key={target.id} value={target.id}>
                {target.name} ({target.address})
              </option>
            ))}
          </select>
          <LineChart series={latencySeries} unit="ms" />
        </div>
      </div>
    </section>
  )
}
