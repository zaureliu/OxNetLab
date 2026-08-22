import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { InterfaceInfo, NetworkInfo } from '../types/api'
import { Card, ErrorBox, Loading } from '../components/ui'
import { formatBytesPerSecond } from '../lib/format'

export function NetworkPage() {
  const [network, setNetwork] = useState<NetworkInfo | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const load = () =>
      api
        .getNetwork()
        .then(setNetwork)
        .catch((err) => setError(err instanceof Error ? err.message : String(err)))
    load()
    const timer = window.setInterval(load, 5000)
    return () => window.clearInterval(timer)
  }, [])

  if (error) return <ErrorBox message={error} />
  if (!network) return <Loading />

  return (
    <section>
      <h1>Network</h1>
      <div className="grid-cards">
        <Card title="Download agregado" value={formatBytesPerSecond(network.download_bps)} />
        <Card title="Upload agregado" value={formatBytesPerSecond(network.upload_bps)} />
      </div>

      <div className="panel">
        <h2>Interfaces</h2>
        <table className="table">
          <thead>
            <tr>
              <th>Interface</th><th>Status</th><th>IPv4</th><th>IPv6</th><th>MAC</th>
              <th>Down</th><th>Up</th><th>Enviados</th><th>Recebidos</th>
            </tr>
          </thead>
          <tbody>
            {network.interfaces.map((iface: InterfaceInfo) => (
              <tr key={iface.name}>
                <td className="mono">{iface.name}</td>
                <td>{iface.is_up === null ? '—' : iface.is_up ? 'UP' : 'DOWN'}</td>
                <td className="mono">{iface.ipv4.join(', ') || '—'}</td>
                <td className="mono">{iface.ipv6.join(', ') || '—'}</td>
                <td className="mono">{iface.mac ?? '—'}</td>
                <td className="mono">{formatBytesPerSecond(iface.recv_bps)}</td>
                <td className="mono">{formatBytesPerSecond(iface.sent_bps)}</td>
                <td className="mono">{(iface.bytes_sent / 1024 / 1024).toFixed(1)} MB</td>
                <td className="mono">{(iface.bytes_recv / 1024 / 1024).toFixed(1)} MB</td>
              </tr>
            ))}
            {network.interfaces.length === 0 && (
              <tr><td colSpan={9}>Nenhuma interface detectada.</td></tr>
            )}
          </tbody>
        </table>
        <p className="muted small">
          Taxas calculadas por diferença entre amostras consecutivas do contador de bytes.
        </p>
      </div>
    </section>
  )
}
