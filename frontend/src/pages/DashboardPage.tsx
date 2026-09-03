import { ChartLegend, LineChart } from '../components/LineChart'
import { Sparkline } from '../components/Sparkline'
import { Card, ConnectivityStrip, ErrorBox, Loading, StatusDot } from '../components/ui'
import { useTelemetry } from '../context/TelemetryContext'
import {
  displayMetric,
  formatBytesPerSecond,
  formatMs,
  formatUptime,
  metricTone,
  pickPrimaryTarget,
  severityClass,
  toSeries,
} from '../lib/format'

export function DashboardPage() {
  const { snapshot, targets, alerts, history, latencyHistory, health, wsStatus, error, loading } = useTelemetry()

  if (error && !snapshot) return <ErrorBox message={error} />
  if ((loading && !snapshot) || !snapshot) return <Loading />

  const onlineCount = targets.filter((target) => target.enabled && target.online === true).length
  const offlineCount = targets.filter((target) => target.enabled && target.online === false).length
  const primary = pickPrimaryTarget(targets)
  const cpuValues = history.map((point) => point.cpu_total)
  const ramValues = history.map((point) => point.ram_percent)
  const rxValues = history.map((point) => point.download_bps)
  const txValues = history.map((point) => point.upload_bps)
  const trafficSeries = [
    { name: 'Download', color: '#3ecf8e', points: toSeries(history, (point) => point.download_bps / 1024) },
    { name: 'Upload', color: '#e6a23c', points: toSeries(history, (point) => point.upload_bps / 1024) },
  ]
  const latencySeries = [{ name: 'Latência', color: '#d17aa8', points: latencyHistory }]
  const avail = snapshot.availability

  return (
    <section>
      <div className="page-header">
        <h1>Dashboard</h1>
        <span className="muted small">
          {snapshot.os_name} · tempo real via WebSocket: {wsStatus}
        </span>
      </div>

      <div className="grid-cards">
        <Card
          title="CPU"
          tone={metricTone(snapshot.cpu_total)}
          availability={avail?.cpu}
          value={displayMetric(avail?.cpu, `${snapshot.cpu_total.toFixed(1)}%`)}
          sub={`${snapshot.cpu_per_core.length} núcleos`}
          spark={<Sparkline values={cpuValues} color="#4aa3df" />}
        />
        <Card
          title="RAM"
          tone={metricTone(snapshot.ram_percent)}
          availability={avail?.ram}
          value={displayMetric(avail?.ram, `${snapshot.ram_percent.toFixed(1)}%`)}
          sub={`${(snapshot.ram_used_mb / 1024).toFixed(1)} GB · ${(snapshot.ram_available_mb / 1024).toFixed(1)} GB livres`}
          spark={<Sparkline values={ramValues} color="#9b8cff" />}
        />
        <Card
          title="Disco"
          tone={snapshot.disk_free_gb < 5 ? 'bad' : 'ok'}
          availability={avail?.disk}
          value={displayMetric(avail?.disk, `${snapshot.disk_percent.toFixed(0)}%`)}
          sub={`${(snapshot.disk_total_gb - snapshot.disk_free_gb).toFixed(1)} GB usados · ${snapshot.disk_free_gb.toFixed(1)} GB livres`}
        />
        <Card
          title="Download"
          availability={avail?.network}
          value={displayMetric(avail?.network, formatBytesPerSecond(snapshot.download_bps))}
          sub="tráfego real da interface"
          spark={<Sparkline values={rxValues} color="#3ecf8e" />}
        />
        <Card
          title="Upload"
          availability={avail?.network}
          value={displayMetric(avail?.network, formatBytesPerSecond(snapshot.upload_bps))}
          sub={snapshot.active_interface ? snapshot.active_interface : 'taxa atual'}
          spark={<Sparkline values={txValues} color="#e6a23c" />}
        />
        <Card title="Uptime" value={formatUptime(snapshot.uptime_seconds)} sub={`${snapshot.process_count} processos`} />
        <Card
          title="Destinos"
          value={`${onlineCount} / ${offlineCount}`}
          sub="online / offline"
        />
        <Card
          title="Latência"
          value={formatMs(primary?.current_latency_ms)}
          sub={primary ? `${primary.name} · loss ${primary.packet_loss_pct.toFixed(0)}%` : 'sem destino público'}
          spark={<Sparkline values={latencyHistory.map((point) => point.v)} color="#d17aa8" />}
        />
      </div>

      <ConnectivityStrip checks={health?.checks ?? []} />

      <div className="charts-grid">
        <div className="panel">
          <h2>Throughput (KB/s)</h2>
          <LineChart series={trafficSeries} height={140} unit="" />
          <ChartLegend series={trafficSeries} />
        </div>
        <div className="panel">
          <h2>Latência do destino principal</h2>
          <LineChart series={latencySeries} height={140} unit="ms" />
        </div>
      </div>

      <div className="two-column">
        <div className="panel">
          <h2>Destinos monitorados</h2>
          <table className="table">
            <thead>
              <tr>
                <th>Nome</th>
                <th>Endereço</th>
                <th>Status</th>
                <th>Latência</th>
                <th>Jitter</th>
                <th>Loss</th>
              </tr>
            </thead>
            <tbody>
              {targets.map((target) => (
                <tr key={target.id}>
                  <td>{target.name}</td>
                  <td className="mono">{target.address}</td>
                  <td>
                    <StatusDot ok={!target.enabled ? null : target.online} />
                  </td>
                  <td className="mono">{formatMs(target.current_latency_ms)}</td>
                  <td className="mono">{formatMs(target.jitter_ms)}</td>
                  <td className="mono">{target.packet_loss_pct.toFixed(0)}%</td>
                </tr>
              ))}
              {targets.length === 0 && (
                <tr>
                  <td colSpan={6}>Nenhum destino cadastrado.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        <div className="panel">
          <h2>Alertas ativos</h2>
          {alerts.length === 0 && <p className="muted">Nenhum alerta ativo.</p>}
          <ul className="alert-mini-list">
            {alerts.slice(0, 8).map((alert) => (
              <li key={alert.id}>
                <span className={severityClass(alert.severity)}>{alert.severity}</span> {alert.title}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  )
}
