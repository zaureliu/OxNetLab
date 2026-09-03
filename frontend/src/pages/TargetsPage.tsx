import { useState } from 'react'
import { api, ApiError } from '../api/client'
import { ErrorBox, Loading, StatusDot } from '../components/ui'
import { useRuntime } from '../context/RuntimeContext'
import { useTelemetry } from '../context/TelemetryContext'
import { formatMs, formatTimestamp } from '../lib/format'

export function TargetsPage() {
  const runtime = useRuntime()
  const readonly = runtime.monitor_mode || runtime.readonly
  const { targets, error, loading, reloadTargets } = useTelemetry()
  const [formError, setFormError] = useState<string | null>(null)
  const [name, setName] = useState('')
  const [address, setAddress] = useState('')

  const load = () => reloadTargets()

  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    setFormError(null)
    try {
      await api.createTarget({ name, address })
      setName('')
      setAddress('')
      load()
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : String(err))
    }
  }

  if (loading && targets.length === 0 && !error) return <Loading />
  if (error && targets.length === 0) return <ErrorBox message={error} />

  return (
    <section>
      <h1>Targets</h1>
      {readonly && <p className="readonly-banner">Monitor Mode — destinos visíveis; criar, alterar ou remover está bloqueado.</p>}

      {!readonly && <div className="panel">
        <h2>Adicionar destino</h2>
        <form className="inline-form" onSubmit={submit}>
          <input
            placeholder="Nome (ex.: Meu servidor)"
            value={name}
            onChange={(event) => setName(event.target.value)}
            maxLength={120}
            required
          />
          <input
            placeholder="Endereço IP ou hostname"
            value={address}
            onChange={(event) => setAddress(event.target.value)}
            maxLength={253}
            required
          />
          <button type="submit">Adicionar</button>
        </form>
        {formError && <p className="error-text">{formError}</p>}
      </div>}

      {error && <ErrorBox message={error} />}

      <div className="panel">
        <h2>Destinos monitorados ({targets.length})</h2>
        <table className="table">
          <thead>
            <tr>
              <th>Nome</th><th>Endereço</th><th>Status</th><th>Lat. atual</th><th>Mín</th><th>Máx</th>
              <th>Média</th><th>Jitter</th><th>Loss</th><th>Amostras</th><th>Último check</th>
              {!readonly && <th>Ações</th>}
            </tr>
          </thead>
          <tbody>
            {targets.map((target) => (
              <tr key={target.id} className={target.enabled ? '' : 'row-disabled'}>
                <td>{target.name}</td>
                <td className="mono">{target.address}</td>
                <td><StatusDot ok={!target.enabled ? null : target.online} /></td>
                <td className="mono">{formatMs(target.current_latency_ms)}</td>
                <td className="mono">{formatMs(target.latency_min_ms)}</td>
                <td className="mono">{formatMs(target.latency_max_ms)}</td>
                <td className="mono">{formatMs(target.latency_avg_ms)}</td>
                <td className="mono">{formatMs(target.jitter_ms)}</td>
                <td className={`mono ${target.packet_loss_pct >= 20 ? 'error-text' : ''}`}>
                  {target.packet_loss_pct.toFixed(0)}%
                </td>
                <td className="mono">{target.samples_in_window}</td>
                <td className="mono small">{formatTimestamp(target.last_check_ts)}</td>
                {!readonly && (
                <td>
                  <button onClick={() => api.updateTarget(target.id, { enabled: !target.enabled }).then(load)}>
                    {target.enabled ? 'Desativar' : 'Ativar'}
                  </button>
                  <button
                    className="danger"
                    onClick={() => {
                      if (window.confirm(`Remover ${target.name}?`)) {
                        api.deleteTarget(target.id).then(load)
                      }
                    }}
                  >
                    Remover
                  </button>
                </td>
                )}
              </tr>
            ))}
            {targets.length === 0 && <tr><td colSpan={readonly ? 11 : 12}>Nenhum destino cadastrado.</td></tr>}
          </tbody>
        </table>
      </div>
    </section>
  )
}
