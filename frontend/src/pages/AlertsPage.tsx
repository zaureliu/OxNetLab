import { useCallback, useEffect, useState } from 'react'
import { api, ApiError } from '../api/client'
import type { AlertItem } from '../types/api'
import { ErrorBox, Loading } from '../components/ui'
import { useRuntime } from '../context/RuntimeContext'
import { formatTimestamp, severityClass } from '../lib/format'

const SEVERITIES = ['', 'INFO', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL']
const STATUSES = ['', 'active', 'resolved']
const TYPES = [
  '',
  'cpu_high',
  'ram_high',
  'disk_low_free',
  'target_offline',
  'latency_high',
  'packet_loss_high',
  'http_endpoint_down',
]

export function AlertsPage() {
  const readonly = useRuntime().monitor_mode
  const [alerts, setAlerts] = useState<AlertItem[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [status, setStatus] = useState('')
  const [severity, setSeverity] = useState('')
  const [type, setType] = useState('')

  const load = useCallback(async () => {
    try {
      const list = await api.listAlerts({ status, severity, type, limit: 300 })
      setAlerts(list)
      setError(null)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : String(err))
    }
  }, [status, severity, type])

  useEffect(() => {
    let inFlight = false
    const run = async () => {
      if (inFlight) return
      inFlight = true
      try {
        await load()
      } finally {
        inFlight = false
      }
    }
    void run()
    const timer = window.setInterval(() => void run(), 15000)
    return () => window.clearInterval(timer)
  }, [load])

  if (!alerts) return <Loading />

  return (
    <section>
      <h1>Alerts</h1>

      <div className="filter-bar">
        <label>
          Status
          <select value={status} onChange={(event) => setStatus(event.target.value)}>
            {STATUSES.map((option) => (
              <option key={option} value={option}>{option || 'todos'}</option>
            ))}
          </select>
        </label>
        <label>
          Severidade
          <select value={severity} onChange={(event) => setSeverity(event.target.value)}>
            {SEVERITIES.map((option) => (
              <option key={option} value={option}>{option || 'todas'}</option>
            ))}
          </select>
        </label>
        <label>
          Tipo
          <select value={type} onChange={(event) => setType(event.target.value)}>
            {TYPES.map((option) => (
              <option key={option} value={option}>{option || 'todos'}</option>
            ))}
          </select>
        </label>
      </div>

      {error && <ErrorBox message={error} />}

      <div className="panel">
        <table className="table">
          <thead>
            <tr>
              <th>Sev.</th><th>Tipo</th><th>Título</th><th>Origem</th><th>Valor</th><th>Threshold</th>
              <th>Status</th><th>Ocorr.</th><th>Visto</th>{!readonly && <th>Ack</th>}
            </tr>
          </thead>
          <tbody>
            {alerts.map((alert) => (
              <tr key={alert.id} className={alert.status === 'resolved' ? 'row-disabled' : ''}>
                <td><span className={severityClass(alert.severity)}>{alert.severity}</span></td>
                <td className="mono small">{alert.type}</td>
                <td>{alert.title}</td>
                <td className="mono small">{alert.source}</td>
                <td className="mono">{alert.observed_value?.toFixed(1) ?? '—'}</td>
                <td className="mono">{alert.threshold?.toFixed(1) ?? '—'}</td>
                <td>{alert.status}</td>
                <td className="mono">{alert.occurrence_count}</td>
                <td className="mono small">{formatTimestamp(new Date(alert.last_seen_at).getTime() / 1000)}</td>
                {!readonly && (
                <td>
                  <button onClick={() => api.ackAlert(alert.id, !alert.acknowledged).then(load)}>
                    {alert.acknowledged ? 'Desfazer' : 'Ack'}
                  </button>
                </td>
                )}
              </tr>
            ))}
            {alerts.length === 0 && <tr><td colSpan={readonly ? 9 : 10}>Nenhum alerta para os filtros selecionados.</td></tr>}
          </tbody>
        </table>
      </div>
    </section>
  )
}
