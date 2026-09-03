import { ChartLegend, LineChart } from '../components/LineChart'
import { Sparkline } from '../components/Sparkline'
import { Card, Clock, ConnectivityStrip, ErrorBox, HealthBadge, Loading, Meter, StatusDot } from '../components/ui'
import { useRuntime } from '../context/RuntimeContext'
import { useTelemetry } from '../context/TelemetryContext'
import { useFullscreen } from '../hooks/useFullscreen'
import { useViewport } from '../hooks/useViewport'
import {
  displayMetric,
  formatBytes,
  formatBytesPerSecond,
  formatClock,
  formatCounterPair,
  formatGb,
  formatMbps,
  formatMs,
  formatPct,
  formatProcessCpu,
  formatUptime,
  metricTone,
  pickPrimaryTarget,
  severityClass,
  toSeries,
} from '../lib/format'

export function MonitorPage() {
  const { toggle: toggleFullscreen, active: fullscreen } = useFullscreen()
  const runtime = useRuntime()
  const { width, height } = useViewport()
  const {
    snapshot,
    targets,
    alerts,
    history,
    latencyHistory,
    jitterHistory,
    health,
    events,
    wsStatus,
    error,
    loading,
  } = useTelemetry()

  if (error && !snapshot) return <ErrorBox message={error} />
  if ((loading && !snapshot) || !snapshot) return <Loading />

  const primary = pickPrimaryTarget(targets)
  const avail = snapshot.availability
  const compact = height < 800
  const showP2 = width >= 1280 && height >= 800
  const showP3 = width >= 1480 && height >= 800
  const showWideCards = width >= 1680 && height >= 800
  const showMinMax = width >= 1680
  const showAvailCol = width >= 1480
  const showDiskIo = (snapshot.disks ?? []).some(
    (disk) => disk.read_bps != null || disk.write_bps != null,
  )
  const cpuSeries = [{ name: 'CPU %', color: '#4aa3df', points: toSeries(history, (point) => point.cpu_total) }]
  const ramSeries = [{ name: 'RAM %', color: '#9b8cff', points: toSeries(history, (point) => point.ram_percent) }]
  const trafficSeries = [
    { name: 'RX', color: '#3ecf8e', points: toSeries(history, (point) => point.download_bps) },
    { name: 'TX', color: '#e6a23c', points: toSeries(history, (point) => point.upload_bps) },
  ]
  const qualitySeries = [
    { name: 'Latência', color: '#d17aa8', points: latencyHistory },
    { name: 'Jitter', color: '#e6a23c', points: jitterHistory },
  ]
  const lastTs = snapshot.ts
  const eventList = events.length > 0
    ? [...events].reverse().slice(0, showP3 ? 10 : 6)
    : alerts.slice(0, 6).map((alert) => ({
        id: String(alert.id),
        ts: new Date(alert.last_seen_at).getTime() / 1000,
        kind: alert.type,
        label: alert.title,
        severity: alert.severity,
      }))

  const layoutClass = [
    'monitor-layout',
    compact ? 'monitor-compact' : '',
    showWideCards ? 'monitor-wide' : '',
    showP2 ? 'monitor-p2' : '',
    showP3 ? 'monitor-p3' : '',
  ]
    .filter(Boolean)
    .join(' ')
  const processCpu = formatProcessCpu(
    snapshot.self_cpu_percent,
    snapshot.self_cpu_host_pct,
    snapshot.cpu_per_core.length,
  )

  return (
    <div className={layoutClass}>
      <header className="monitor-header">
        <span className="monitor-brand">OXNETLAB</span>
        <HealthBadge overall={health?.overall} />
        {runtime.monitor_mode && <span className="mode-pill">READ-ONLY</span>}
        <span className="monitor-host mono">
          {snapshot.hostname}
          {snapshot.os_name ? ` · ${snapshot.os_name}` : ''}
          {snapshot.active_interface ? ` · ${snapshot.active_interface}` : ''}
          {snapshot.active_ipv4 ? ` ${snapshot.active_ipv4}` : ''}
        </span>
        <span className="muted">up {formatUptime(snapshot.uptime_seconds)}</span>
        <Clock />
        <button type="button" className="ghost-btn" onClick={() => void toggleFullscreen()} title="Tela cheia (F11)">
          {fullscreen ? 'Janela' : 'Tela cheia'}
        </button>
      </header>

      <div className="monitor-metrics">
        <Card
          title="CPU"
          tone={metricTone(snapshot.cpu_total)}
          availability={avail?.cpu}
          value={displayMetric(avail?.cpu, `${snapshot.cpu_total.toFixed(1)}%`)}
          sub={`${snapshot.cpu_per_core.length} núcleos${snapshot.cpu_freq_mhz ? ` · ${(snapshot.cpu_freq_mhz / 1000).toFixed(2)} GHz` : ''}`}
          spark={<Sparkline values={history.map((point) => point.cpu_total)} color="#4aa3df" />}
        />
        <Card
          title="RAM"
          tone={metricTone(snapshot.ram_percent)}
          availability={avail?.ram}
          value={displayMetric(avail?.ram, `${snapshot.ram_percent.toFixed(1)}%`)}
          sub={`${formatGb(snapshot.ram_used_mb / 1024)} · ${formatGb(snapshot.ram_available_mb / 1024)} livres`}
          spark={<Sparkline values={history.map((point) => point.ram_percent)} color="#9b8cff" />}
        />
        <Card
          title="Disco"
          tone={snapshot.disk_free_gb < 5 ? 'bad' : 'ok'}
          availability={avail?.disk}
          value={displayMetric(avail?.disk, `${snapshot.disk_percent.toFixed(0)}%`)}
          sub={`${snapshot.disk_free_gb.toFixed(1)} GB livres`}
        />
        <Card
          title="Download"
          availability={avail?.network}
          value={displayMetric(avail?.network, formatBytesPerSecond(snapshot.download_bps))}
          sub={`RX ${formatBytes(snapshot.bytes_recv ?? 0)}`}
          spark={<Sparkline values={history.map((point) => point.download_bps)} color="#3ecf8e" />}
        />
        <Card
          title="Upload"
          availability={avail?.network}
          value={displayMetric(avail?.network, formatBytesPerSecond(snapshot.upload_bps))}
          sub={`TX ${formatBytes(snapshot.bytes_sent ?? 0)}`}
          spark={<Sparkline values={history.map((point) => point.upload_bps)} color="#e6a23c" />}
        />
        <Card
          title="Latência"
          value={formatMs(primary?.current_latency_ms)}
          sub={
            primary
              ? `${primary.name} · jitter ${formatMs(primary.jitter_ms)} · loss ${formatPct(primary.packet_loss_pct)}`
              : `${snapshot.process_count} processos`
          }
          spark={<Sparkline values={latencyHistory.map((point) => point.v)} color="#d17aa8" />}
        />
        {showWideCards && (
          <>
            <Card title="Jitter" value={formatMs(primary?.jitter_ms)} sub={primary?.name ?? '—'} />
            <Card
              title="Packet loss"
              value={primary ? formatPct(primary.packet_loss_pct) : '—'}
              tone={primary && primary.packet_loss_pct >= 10 ? 'bad' : 'ok'}
            />
          </>
        )}
      </div>

      <ConnectivityStrip checks={health?.checks ?? []} />

      <div className="monitor-charts">
        <div className="panel panel-chart">
          <h2>CPU + RAM</h2>
          <LineChart series={[...cpuSeries, ...ramSeries]} height={compact ? 72 : 88} unit="%" />
          <ChartLegend series={[...cpuSeries, ...ramSeries]} />
        </div>
        <div className="panel panel-chart">
          <h2>RX + TX</h2>
          <LineChart series={trafficSeries} height={compact ? 72 : 88} formatValue={formatBytesPerSecond} />
          <ChartLegend series={trafficSeries} />
        </div>
        <div className="panel panel-chart">
          <h2>Latência + Jitter</h2>
          <LineChart series={qualitySeries} height={compact ? 72 : 88} unit="ms" />
          <ChartLegend series={qualitySeries} />
        </div>
      </div>

      <div className="monitor-fill">
        {showP2 && (
          <div className="panel span-disks">
            <h2>Volumes</h2>
            <table className="table">
              <thead>
                <tr>
                  <th>Vol</th>
                  <th>Uso</th>
                  <th>Livre</th>
                  <th>Health</th>
                  {showDiskIo && <th>R/W</th>}
                </tr>
              </thead>
              <tbody>
                {snapshot.disks.map((disk) => (
                  <tr key={disk.mount}>
                    <td className="mono">{disk.mount}</td>
                    <td>
                      {disk.percent.toFixed(0)}%
                      <Meter percent={disk.percent} />
                    </td>
                    <td className="mono">{disk.free_gb.toFixed(1)} GB</td>
                    <td>
                      <span className={`badge ${disk.health === 'CRITICAL' ? 'badge-critical' : disk.health === 'WARNING' ? 'badge-medium' : 'badge-ok'}`}>
                        {disk.health ?? 'HEALTHY'}
                      </span>
                    </td>
                    {showDiskIo && (
                      <td className="mono small">
                        {disk.read_bps == null && disk.write_bps == null
                          ? '—'
                          : `${formatBytesPerSecond(disk.read_bps ?? 0)} / ${formatBytesPerSecond(disk.write_bps ?? 0)}`}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
            {(snapshot.disk_read_bps != null || snapshot.disk_write_bps != null) && (
              <p className="muted small">
                Host {formatBytesPerSecond(snapshot.disk_read_bps ?? 0)} read · {formatBytesPerSecond(snapshot.disk_write_bps ?? 0)} write
              </p>
            )}
          </div>
        )}

        <div className="span-mid">
        <div className="panel span-quality">
          <h2>Qualidade {primary ? `· ${primary.name}` : ''}</h2>
          <div className="kv-grid">
            <div><span>Atual</span><strong>{formatMs(primary?.current_latency_ms)}</strong></div>
            <div><span>Média</span><strong>{formatMs(primary?.latency_avg_ms)}</strong></div>
            <div><span>Mín</span><strong>{formatMs(primary?.latency_min_ms)}</strong></div>
            <div><span>Máx</span><strong>{formatMs(primary?.latency_max_ms)}</strong></div>
            <div><span>p95</span><strong>{formatMs(primary?.latency_p95_ms)}</strong></div>
            <div><span>Jitter</span><strong>{formatMs(primary?.jitter_ms)}</strong></div>
            <div><span>Loss</span><strong>{primary ? formatPct(primary.packet_loss_pct) : '—'}</strong></div>
            <div><span>Disponib.</span><strong>{primary ? formatPct(primary.session_availability_pct, 1) : '—'}</strong></div>
          </div>
        </div>
        <div className="panel span-events">
          <h2>Events / Alerts</h2>
          {eventList.length === 0 && <p className="muted">Sistema saudável — nenhum evento recente.</p>}
          <ul className="event-feed">
            {eventList.map((event) => (
              <li key={event.id}>
                <span className="mono small">{formatClock(event.ts)}</span>
                <span className={severityClass(event.severity)}>{event.kind}</span>
                <span>{event.label}</span>
              </li>
            ))}
          </ul>
        </div>
        </div>

        {showP2 && (
          <div className="panel span-net">
            <h2>Interface ativa</h2>
            <div className="kv-grid">
              <div><span>Link</span><strong>{formatMbps(snapshot.link_speed_mbps)}</strong></div>
              <div><span>Utilização</span><strong>{formatPct(snapshot.link_util_pct, 1)}</strong></div>
              <div><span>RX</span><strong>{formatBytesPerSecond(snapshot.download_bps)}</strong></div>
              <div><span>TX</span><strong>{formatBytesPerSecond(snapshot.upload_bps)}</strong></div>
              <div><span>Bytes RX</span><strong>{formatBytes(snapshot.bytes_recv ?? 0)}</strong></div>
              <div><span>Bytes TX</span><strong>{formatBytes(snapshot.bytes_sent ?? 0)}</strong></div>
              <div><span>Pkts RX</span><strong>{snapshot.packets_recv ?? '—'}</strong></div>
              <div><span>Pkts TX</span><strong>{snapshot.packets_sent ?? '—'}</strong></div>
              <div>
                <span>Erros</span>
                <strong>
                  {formatCounterPair(
                    (snapshot.errors_in ?? 0) + (snapshot.errors_out ?? 0),
                    (snapshot.errors_in_delta ?? 0) + (snapshot.errors_out_delta ?? 0),
                  )}
                </strong>
              </div>
              <div>
                <span>Drops</span>
                <strong>
                  {formatCounterPair(
                    (snapshot.drops_in ?? 0) + (snapshot.drops_out ?? 0),
                    (snapshot.drops_in_delta ?? 0) + (snapshot.drops_out_delta ?? 0),
                  )}
                </strong>
              </div>
              <div><span>TCP</span><strong>{snapshot.tcp_connections ?? '—'}</strong></div>
              <div><span>Procs</span><strong>{snapshot.process_count}{snapshot.thread_count ? ` / ${snapshot.thread_count} thr` : ''}</strong></div>
            </div>
          </div>
        )}

        <div className="panel span-targets">
          <h2>Destinos</h2>
          <table className="table">
            <thead>
              <tr>
                <th>Target</th>
                <th>Status</th>
                <th>Atual</th>
                <th>Avg</th>
                {showMinMax && <th>Min</th>}
                {showMinMax && <th>Max</th>}
                <th>Jitter</th>
                <th>Loss</th>
                {showAvailCol && <th>Avail</th>}
              </tr>
            </thead>
            <tbody>
              {targets.map((target) => (
                <tr key={target.id}>
                  <td>
                    {target.name}
                    <div className="mono small muted">{target.address}</div>
                  </td>
                  <td>
                    <StatusDot ok={!target.enabled ? null : target.online} />
                  </td>
                  <td className="mono">{formatMs(target.current_latency_ms)}</td>
                  <td className="mono">{formatMs(target.latency_avg_ms)}</td>
                  {showMinMax && <td className="mono">{formatMs(target.latency_min_ms)}</td>}
                  {showMinMax && <td className="mono">{formatMs(target.latency_max_ms)}</td>}
                  <td className="mono">{formatMs(target.jitter_ms)}</td>
                  <td className="mono">{formatPct(target.packet_loss_pct)}</td>
                  {showAvailCol && (
                    <td className="mono">
                      {target.samples_in_window
                        ? formatPct(target.session_availability_pct, 1)
                        : '—'}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {showP3 && (
          <div className="panel span-side">
            <h2>Top processes</h2>
            <table className="table">
              <thead>
                <tr>
                  <th>Processo</th>
                  <th>CPU</th>
                  <th>RAM</th>
                  {width >= 1920 && <th>PID</th>}
                </tr>
              </thead>
              <tbody>
                {(snapshot.top_processes ?? []).map((proc) => (
                  <tr key={proc.pid}>
                    <td className="truncate">{proc.name}</td>
                    <td className="mono">{proc.cpu_percent.toFixed(1)}%</td>
                    <td className="mono">{proc.rss_mb.toFixed(0)} MB</td>
                    {width >= 1920 && <td className="mono small">{proc.pid}</td>}
                  </tr>
                ))}
              </tbody>
            </table>
            <h2 className="runtime-heading">OxNetLab</h2>
            <div className="kv-grid kv-tight">
              <div><span>WS</span><strong>{wsStatus.toUpperCase()}</strong></div>
              <div><span>Update</span><strong>{formatClock(lastTs)}</strong></div>
              <div><span>Cycle</span><strong>{snapshot.cycle_duration_ms != null ? `${snapshot.cycle_duration_ms.toFixed(0)} ms` : '—'}</strong></div>
              <div>
                <span>{processCpu.label}</span>
                <strong title={processCpu.sub}>{processCpu.sub ? `${processCpu.value} · ${processCpu.sub}` : processCpu.value}</strong>
              </div>
              <div><span>RAM self</span><strong>{snapshot.self_rss_mb != null ? `${snapshot.self_rss_mb.toFixed(0)} MB` : '—'}</strong></div>
              <div><span>DB</span><strong>{health?.database_ok ? 'OK' : '—'}</strong></div>
              {snapshot.swap_percent != null && (
                <div><span>Swap</span><strong>{formatPct(snapshot.swap_percent, 1)}</strong></div>
              )}
              {snapshot.cpu_temp_c != null && (
                <div><span>Temp</span><strong>{snapshot.cpu_temp_c.toFixed(0)} °C</strong></div>
              )}
              {snapshot.backend_uptime_seconds != null && (
                <div><span>Backend</span><strong>{formatUptime(snapshot.backend_uptime_seconds)}</strong></div>
              )}
            </div>
            {snapshot.cpu_per_core.length > 0 && (
              <>
                <h2 className="runtime-heading">CPU por núcleo</h2>
                <div className="cores-mini">
                  {snapshot.cpu_per_core.map((value, index) => (
                    <div key={index} className={`core-mini ${value > 85 ? 'core-hot' : ''}`} title={`CPU ${index}`}>
                      <span>{index}</span>
                      <strong>{value.toFixed(0)}</strong>
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
