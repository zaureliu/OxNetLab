import { useEffect, useState } from 'react'
import { api, ApiError } from '../api/client'
import type { DnsResult } from '../types/api'
import { ErrorBox, Loading } from '../components/ui'
import { useRuntime } from '../context/RuntimeContext'
import { formatTimestamp } from '../lib/format'

export function DnsPage() {
  const readonly = useRuntime().monitor_mode
  const [results, setResults] = useState<DnsResult[] | null>(null)
  const [domains, setDomains] = useState<string[]>([])
  const [domainInput, setDomainInput] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [running, setRunning] = useState(false)

  const load = async () => {
    try {
      const [list, config] = await Promise.all([api.listDnsResults(), api.getDnsDomains()])
      setResults(list)
      setDomains(config.domains)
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
  }, [])

  const runCheck = async () => {
    if (!domainInput.trim()) return
    setRunning(true)
    try {
      await api.runDnsCheck(domainInput.trim())
      await load()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : String(err))
    } finally {
      setRunning(false)
    }
  }

  const saveDomains = async (next: string[]) => {
    try {
      await api.setDnsDomains(next)
      await load()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : String(err))
    }
  }

  if (error && !results) return <ErrorBox message={error} />
  if (!results) return <Loading />

  return (
    <section>
      <h1>DNS</h1>
      {readonly && <p className="readonly-banner">Monitor Mode — consultas on-demand e edição de domínios bloqueadas.</p>}

      {!readonly && <div className="panel">
        <h2>Executar check agora</h2>
        <div className="inline-form">
          <input
            placeholder="dominio.com"
            value={domainInput}
            onChange={(event) => setDomainInput(event.target.value)}
            maxLength={253}
          />
          <button onClick={runCheck} disabled={running}>
            {running ? 'Resolvendo…' : 'Consultar'}
          </button>
        </div>
      </div>}

      <div className="panel">
        <h2>Domínios monitorados periodicamente</h2>
        <ul className="chip-list">
          {domains.map((domain) => (
            <li key={domain}>
              {domain}
              {!readonly && (
              <button className="chip-remove" title="Remover" onClick={() => saveDomains(domains.filter((d) => d !== domain))}>
                ×
              </button>
              )}
            </li>
          ))}
          {domains.length === 0 && <li className="muted">Nenhum domínio configurado.</li>}
        </ul>
        {!readonly && (
        <form
          className="inline-form"
          onSubmit={(event) => {
            event.preventDefault()
            if (domainInput.trim() && !domains.includes(domainInput.trim().toLowerCase())) {
              saveDomains([...domains, domainInput.trim().toLowerCase()])
              setDomainInput('')
            }
          }}
        >
          <input
            placeholder="adicionar domínio à lista"
            value={domainInput}
            onChange={(event) => setDomainInput(event.target.value)}
          />
          <button type="submit">Adicionar à lista</button>
        </form>
        )}
      </div>

      {error && <ErrorBox message={error} />}

      <div className="panel">
        <h2>Histórico de consultas</h2>
        <table className="table">
          <thead>
            <tr><th>Domínio</th><th>Resolver</th><th>Status</th><th>IPs</th><th>Duração</th><th>Quando</th></tr>
          </thead>
          <tbody>
            {results.slice(0, 100).map((result) => (
              <tr key={result.id}>
                <td className="mono">{result.domain}</td>
                <td>{result.resolver}</td>
                <td>
                  <span className={`badge ${result.success ? 'badge-ok' : 'badge-high'}`}>
                    {result.success ? 'OK' : 'FALHA'}
                  </span>
                </td>
                <td className="mono small">{result.ips.join(', ') || result.error || '—'}</td>
                <td className="mono">{result.duration_ms !== null ? `${result.duration_ms.toFixed(1)} ms` : '—'}</td>
                <td className="mono small">{formatTimestamp(result.ts)}</td>
              </tr>
            ))}
            {results.length === 0 && <tr><td colSpan={6}>Sem consultas registradas ainda.</td></tr>}
          </tbody>
        </table>
      </div>
    </section>
  )
}
