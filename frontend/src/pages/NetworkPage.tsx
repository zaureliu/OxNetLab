import { Card, ErrorBox, Loading } from '../components/ui'
import { Sparkline } from '../components/Sparkline'
import { useTelemetry } from '../context/TelemetryContext'
import { formatBytes, formatBytesPerSecond } from '../lib/format'
import type { InterfaceInfo } from '../types/api'

export function NetworkPage() {
  const { network, snapshot, history, error, loading } = useTelemetry()

  if (error && !network) return <ErrorBox message={error} />
  if ((loading && !network) || !network) return <Loading />

  const rxValues = history.map((point) => point.download_bps)
  const txValues = history.map((point) => point.upload_bps)

  return (
    <section>
      <div className="page-header">
        <h1>Network</h1>
        <span className="muted small">Taxas por diferença dos contadores de bytes da interface local</span>
      </div>
      <div className="grid-cards">
        <Card
          title="Download agregado"
          value={formatBytesPerSecond(network.download_bps)}
          spark={<Sparkline values={rxValues} color="#3ecf8e" />}
        />
        <Card
          title="Upload agregado"
          value={formatBytesPerSecond(network.upload_bps)}
          spark={<Sparkline values={txValues} color="#e6a23c" />}
        />
        <Card
          title="Interface ativa"
          value={network.active_interface || snapshot?.active_interface || '—'}
          sub={network.active_ipv4 || snapshot?.active_ipv4 || ''}
        />
        <Card
          title="Bytes recebidos"
          value={formatBytes(snapshot?.bytes_recv ?? 0)}
          sub={`enviados ${formatBytes(snapshot?.bytes_sent ?? 0)}`}
        />
      </div>

      <div className="panel">
        <h2>Interfaces</h2>
        <table className="table">
          <thead>
            <tr>
              <th>Interface</th>
              <th>Status</th>
              <th>IPv4</th>
              <th>IPv6</th>
              <th>MAC</th>
              <th>Down</th>
              <th>Up</th>
              <th>Enviados</th>
              <th>Recebidos</th>
            </tr>
          </thead>
          <tbody>
            {network.interfaces.map((iface: InterfaceInfo) => (
              <tr key={iface.name} className={iface.name === network.active_interface ? '' : ''}>
                <td className="mono">{iface.name}</td>
                <td>{iface.is_up === null ? '—' : iface.is_up ? 'UP' : 'DOWN'}</td>
                <td className="mono">{iface.ipv4.join(', ') || '—'}</td>
                <td className="mono">{iface.ipv6.join(', ') || '—'}</td>
                <td className="mono">{iface.mac ?? '—'}</td>
                <td className="mono">{formatBytesPerSecond(iface.recv_bps)}</td>
                <td className="mono">{formatBytesPerSecond(iface.sent_bps)}</td>
                <td className="mono">{formatBytes(iface.bytes_sent)}</td>
                <td className="mono">{formatBytes(iface.bytes_recv)}</td>
              </tr>
            ))}
            {network.interfaces.length === 0 && (
              <tr>
                <td colSpan={9}>Nenhuma interface detectada.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  )
}
