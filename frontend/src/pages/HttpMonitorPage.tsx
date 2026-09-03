import { useEffect, useState } from 'react'
import { api, ApiError } from '../api/client'
import type { HttpCheckResult, HttpEndpointStatus } from '../types/api'
import { ErrorBox, Loading, StatusDot } from '../components/ui'
import { useRuntime } from '../context/RuntimeContext'
import { formatTimestamp } from '../lib/format'

export function HttpMonitorPage() {
  const readonly = useRuntime().monitor_mode
  const [endpoints, setEndpoints] = useState<HttpEndpointStatus[] | null>(null)
  const [results, setResults] = useState<HttpCheckResult[]>([])
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [formError, setFormError] = useState<string | null>(null)
  const [name, setName] = useState('')
  const [url, setUrl] = useState('')

  const load = async () => {
    try {
      const list = await api.listHttpEndpoints()
      setEndpoints(list)
      const effectiveId = selectedId ?? (list[0]?.id ?? null)
      setResults(await api.listHttpResults(effectiveId ?? undefined))
    } catch (err) {
      setError(err instanceof ApiError ? err.message : String(err))
    }
  }

  useEffect(() => {
    let cancelled = false
    let inFlight = false
    const run = async () => {
      if (inFlight) return
      inFlight = true
      try {
        if (!cancelled) await load()
      } finally {
        inFlight = false
      }
    }
    void run()
    const timer = window.setInterval(() => void run(), 20000)
    return () => {
      cancelled = true
      window.clearInterval(timer)
    }
  }, [selectedId])

  if (error && !endpoints) return <ErrorBox message={error} />
  if (!endpoints) return <Loading />

  return (
    <section>
      <h1>HTTP Monitor</h1>
      {readonly && <p className="readonly-banner">Monitor Mode — endpoints visíveis; criar, alterar, remover ou forçar check está bloqueado.</p>}

      {!readonly && <div className="panel">
        <h2>Adicionar endpoint</h2>
        <form
          className="inline-form"
          onSubmit={async (event) => {
            event.preventDefault()
            setFormError(null)
            try {
              await api.createHttpEndpoint({ name, url: url.trim() })
              setName('')
              setUrl('')
              load()
            } catch (err) {
              setFormError(err instanceof ApiError ? err.message : String(err))
            }
          }}
        >
          <input placeholder="Nome" value={name} onChange={(event) => setName(event.target.value)} required maxLength={120} />
          <input
            placeholder="https://exemplo.com"
            value={url}
            onChange={(event) => setUrl(event.target.value)}
            required
            maxLength={2048}
          />
          <button type="submit">Adicionar</button>
        </form>
        {formError && <p className="error-text">{formError}</p>}
      </div>}

      <div className="panel">
        <h2>Endpoints cadastrados</h2>
        <table className="table">
          <thead>
            <tr><th>Nome</th><th>URL</th><th>Status</th><th>HTTP</th><th>Tempo</th><th>Último check</th><th>{readonly ? 'Histórico' : 'Ações'}</th></tr>
          </thead>
          <tbody>
            {endpoints.map((endpoint) => (
              <tr key={endpoint.id} className={endpoint.enabled ? '' : 'row-disabled'}>
                <td>{endpoint.name}</td>
                <td className="mono small">{endpoint.url}</td>
                <td><StatusDot ok={!endpoint.enabled ? null : endpoint.online} /></td>
                <td className="mono">{endpoint.last_status_code ?? '—'}</td>
                <td className="mono">{endpoint.last_response_ms !== null ? `${endpoint.last_response_ms.toFixed(0)} ms` : '—'}</td>
                <td className="mono small">{formatTimestamp(endpoint.last_check_ts)}</td>
                <td>
                  {!readonly && (
                    <>
                      <button onClick={() => api.checkHttpEndpointNow(endpoint.id).then(load)}>Check</button>
                      <button onClick={() => api.updateHttpEndpoint(endpoint.id, { enabled: !endpoint.enabled }).then(load)}>
                        {endpoint.enabled ? 'Desativar' : 'Ativar'}
                      </button>
                      <button
                        className="danger"
                        onClick={() => {
                          if (window.confirm(`Remover ${endpoint.name}?`)) {
                            api.deleteHttpEndpoint(endpoint.id).then(load)
                          }
                        }}
                      >
                        Remover
                      </button>
                    </>
                  )}
                  <button onClick={() => setSelectedId(endpoint.id)}>Histórico ↓</button>
                </td>
              </tr>
            ))}
            {endpoints.length === 0 && <tr><td colSpan={7}>Nenhum endpoint cadastrado.</td></tr>}
          </tbody>
        </table>
      </div>

      <div className="panel">
        <h2>Histórico de verificações{selectedId ? ` (endpoint #${selectedId})` : ''}</h2>
        {selectedId && (
          <button className="link" onClick={() => setSelectedId(null)}>mostrar todos</button>
        )}
        <table className="table">
          <thead>
            <tr><th>Quando</th><th>URL</th><th>Status</th><th>Online</th><th>Duração</th><th>Erro</th></tr>
          </thead>
          <tbody>
            {results.slice(0, 100).map((result) => (
              <tr key={result.id}>
                <td className="mono small">{formatTimestamp(result.ts)}</td>
                <td className="mono small">{result.url}</td>
                <td className="mono">{result.status_code ?? '—'}</td>
                <td><StatusDot ok={result.online} /></td>
                <td className="mono">{result.duration_ms !== null ? `${result.duration_ms.toFixed(0)} ms` : '—'}</td>
                <td className="small">{result.error ?? ''}</td>
              </tr>
            ))}
            {results.length === 0 && <tr><td colSpan={6}>Sem verificações registradas.</td></tr>}
          </tbody>
        </table>
      </div>
    </section>
  )
}
