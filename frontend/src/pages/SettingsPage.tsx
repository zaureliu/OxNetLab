import { useEffect, useState } from 'react'
import { api, ApiError } from '../api/client'
import type { SettingsMap } from '../types/api'
import { ErrorBox, Loading } from '../components/ui'
import { useRuntime } from '../context/RuntimeContext'

const NUMERIC_KEYS: { key: string; label: string; hint?: string }[] = [
  { key: 'collect_interval_seconds', label: 'Intervalo de coleta (s)' },
  { key: 'retention_hours', label: 'Retenção de histórico (h)' },
  { key: 'cpu_threshold_percent', label: 'Limite CPU (%)' },
  { key: 'ram_threshold_percent', label: 'Limite RAM (%)' },
  { key: 'disk_min_free_gb', label: 'Mínimo livre em disco (GB)' },
  { key: 'latency_threshold_ms', label: 'Limite de latência (ms)' },
  { key: 'packet_loss_threshold_pct', label: 'Limite de packet loss (%)' },
  { key: 'dns_check_interval_seconds', label: 'Intervalo DNS checks (s)' },
  { key: 'http_check_interval_seconds', label: 'Intervalo HTTP checks (s)' },
  { key: 'alert_cooldown_seconds', label: 'Cooldown de alertas (s)' },
  { key: 'alert_persistence_samples', label: 'Amostras consecutivas para alerta CPU/RAM' },
  { key: 'ping_timeout_ms', label: 'Timeout ping (ms)' },
]

export function SettingsPage() {
  const runtime = useRuntime()
  const readonly = runtime.monitor_mode || runtime.readonly
  const [values, setValues] = useState<SettingsMap | null>(null)
  const [draft, setDraft] = useState<SettingsMap>({})
  const [error, setError] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)

  const load = async () => {
    try {
      const payload = await api.getSettings()
      setValues(payload.values)
      setDraft({})
      setError(null)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : String(err))
    }
  }

  useEffect(() => {
    load()
  }, [])

  if (!values) return <Loading />

  const dirtyCount = Object.keys(draft).length

  return (
    <section>
      <h1>Settings</h1>
      {readonly && (
        <p className="readonly-banner">Monitor Mode ativo — parâmetros visíveis, alterações bloqueadas no backend.</p>
      )}
      {error && <ErrorBox message={error} />}
      <div className="panel">
        <h2>Parâmetros do coletor e alertas</h2>
        <table className="table settings-table">
          <thead>
            <tr>
              <th>Configuração</th>
              <th>Valor atual</th>
              {!readonly && <th>Novo valor</th>}
            </tr>
          </thead>
          <tbody>
            {NUMERIC_KEYS.map(({ key, label, hint }) => (
              <tr key={key}>
                <td>{label}{hint ? ` — ${hint}` : ''}</td>
                <td className="mono">{values[key]}</td>
                {!readonly && (
                <td>
                  <input
                    className="setting-input"
                    value={draft[key] ?? ''}
                    placeholder={values[key]}
                    onChange={(event) => {
                      const next = { ...draft }
                      if (event.target.value === '') {
                        delete next[key]
                      } else {
                        next[key] = event.target.value
                      }
                      setDraft(next)
                      setSaved(false)
                    }}
                  />
                </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
        <div className="inline-form">
          {!readonly && (
          <button
            disabled={dirtyCount === 0}
            onClick={async () => {
              try {
                await api.updateSettings(draft)
                await load()
                setSaved(true)
              } catch (err) {
                setError(err instanceof ApiError ? err.message : String(err))
              }
            }}
          >
            Salvar ({dirtyCount})
          </button>
          )}
          {dirtyCount > 0 && !readonly && (
            <button className="link" onClick={() => setDraft({})}>descartar alterações</button>
          )}
          {saved && <span className="muted">Configurações salvas.</span>}
        </div>
      </div>

      <div className="panel">
        <h2>Exportação de dados</h2>
        <p className="muted">Downloads gerados a partir dos dados reais armazenados no SQLite:</p>
        <div className="chip-list">
          {['metrics', 'ping', 'alerts', 'dns', 'http'].flatMap((dataset) =>
            ['csv', 'json'].map((format) => (
              <a key={`${dataset}-${format}`} className="chip-link" href={api.exportUrl(dataset, format as 'csv' | 'json')}>
                {dataset}.{format}
              </a>
            )),
          )}
        </div>
      </div>
    </section>
  )
}
