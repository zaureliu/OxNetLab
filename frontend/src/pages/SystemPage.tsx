import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { SystemSnapshot } from '../types/api'
import { Card, ErrorBox, Gauge, Loading } from '../components/ui'
import { formatBytesPerSecond, formatTimestamp, formatUptime } from '../lib/format'
import { useWebSocket } from '../hooks/useWebSocket'

export function SystemPage() {
  const [snapshot, setSnapshot] = useState<SystemSnapshot | null>(null)
  const [error, setError] = useState<string | null>(null)
  const { lastEvent } = useWebSocket()

  useEffect(() => {
    api.getSystemLatest()
      .then(setSnapshot)
      .catch((err) => setError(err instanceof Error ? err.message : String(err)))
  }, [])

  useEffect(() => {
    if (lastEvent && lastEvent.type === 'metrics') {
      setSnapshot(lastEvent.data as SystemSnapshot)
    }
  }, [lastEvent])

  if (error) return <ErrorBox message={error} />
  if (!snapshot) return <Loading />

  return (
    <section>
      <h1>System</h1>
      <div className="gauges-row">
        <Gauge percent={snapshot.cpu_total} label="CPU total" />
        <Gauge percent={snapshot.ram_percent} label="RAM" />
        <Gauge percent={snapshot.disk_percent} label="Disco" />
      </div>

      <div className="grid-cards">
        <Card title="Frequência CPU" value={snapshot.cpu_freq_mhz ? `${(snapshot.cpu_freq_mhz / 1000).toFixed(2)} GHz` : '—'} />
        <Card title="RAM usada" value={`${(snapshot.ram_used_mb / 1024).toFixed(2)} GB`} sub={`disponível ${(snapshot.ram_available_mb / 1024).toFixed(2)} GB`} />
        <Card title="Uptime" value={formatUptime(snapshot.uptime_seconds)} />
        <Card title="Processos" value={String(snapshot.process_count)} />
        <Card title="Download atual" value={formatBytesPerSecond(snapshot.download_bps)} />
        <Card title="Upload atual" value={formatBytesPerSecond(snapshot.upload_bps)} />
      </div>

      <div className="panel">
        <h2>CPU por núcleo</h2>
        <div className="cores-grid">
          {snapshot.cpu_per_core.map((value, index) => (
            <div key={index} className={`core-box ${value > 85 ? 'core-hot' : ''}`}>
              <span className="core-index">{index}</span>
              <strong>{value.toFixed(0)}%</strong>
            </div>
          ))}
        </div>
      </div>

      <div className="panel">
        <h2>Discos</h2>
        <table className="table">
          <thead>
            <tr><th>Ponto de montagem</th><th>Total</th><th>Livre</th><th>Usado</th><th>Uso</th></tr>
          </thead>
          <tbody>
            {snapshot.disks.map((disk) => (
              <tr key={disk.mount}>
                <td className="mono">{disk.mount}</td>
                <td>{disk.total_gb.toFixed(1)} GB</td>
                <td>{disk.free_gb.toFixed(1)} GB</td>
                <td>{disk.used_gb.toFixed(1)} GB</td>
                <td>{disk.percent.toFixed(1)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="muted small">Última coleta: {formatTimestamp(snapshot.ts)}</p>
      </div>
    </section>
  )
}
