export function formatBytesPerSecond(bps: number): string {
  if (!Number.isFinite(bps) || bps <= 0) return '0 B/s'
  const units = ['B/s', 'KB/s', 'MB/s', 'GB/s']
  let value = bps
  let unitIndex = 0
  while (value >= 1024 && unitIndex < units.length - 1) {
    value /= 1024
    unitIndex += 1
  }
  return `${value.toFixed(unitIndex === 0 ? 0 : 1)} ${units[unitIndex]}`
}

export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  let value = bytes
  let unitIndex = 0
  while (value >= 1024 && unitIndex < units.length - 1) {
    value /= 1024
    unitIndex += 1
  }
  return `${value.toFixed(unitIndex === 0 ? 0 : 1)} ${units[unitIndex]}`
}

export const MAX_METRIC_HISTORY = 240
export const MAX_PING_HISTORY = 180
export const MAX_EVENTS = 24

export function historyLimitForWidth(width: number): number {
  if (width >= 3840) return 240
  if (width >= 2560) return 180
  if (width >= 1920) return 120
  if (width >= 1600) return 90
  return 60
}

export function pingLimitForWidth(width: number): number {
  if (width >= 3840) return 180
  if (width >= 2560) return 120
  if (width >= 1920) return 90
  return 48
}

export function displayMetric(availability: string | undefined, formatted: string): string {
  const status = (availability || 'AVAILABLE').toUpperCase()
  if (status === 'UNAVAILABLE') return 'UNAVAILABLE'
  if (status === 'REQUIRES_ELEVATION') return 'REQUIRES_ELEVATION'
  return formatted
}

export function availabilityClass(status: string | undefined): string {
  switch ((status || 'AVAILABLE').toUpperCase()) {
    case 'AVAILABLE':
      return 'avail-available'
    case 'DEGRADED':
      return 'avail-degraded'
    case 'UNAVAILABLE':
    case 'REQUIRES_ELEVATION':
      return 'avail-unavailable'
    default:
      return 'avail-available'
  }
}

export function appendBounded<T>(items: T[], next: T, max: number): T[] {
  if (max <= 0) return []
  if (items.length < max) return [...items, next]
  return [...items.slice(items.length - max + 1), next]
}

export function healthClass(overall: string | undefined): string {
  switch ((overall || 'UNKNOWN').toUpperCase()) {
    case 'HEALTHY':
      return 'health-healthy'
    case 'WARNING':
      return 'health-warning'
    case 'CRITICAL':
      return 'health-critical'
    case 'INITIALIZING':
      return 'health-initializing'
    default:
      return 'health-unknown'
  }
}

export function isLoopbackAddress(address: string): boolean {
  const value = address.trim().toLowerCase()
  return value === '127.0.0.1' || value === '::1' || value === 'localhost' || value.startsWith('127.')
}

export function isPrivateAddress(address: string): boolean {
  if (isLoopbackAddress(address)) return true
  if (address.startsWith('10.')) return true
  if (address.startsWith('192.168.')) return true
  if (address.startsWith('169.254.')) return true
  const match = /^172\.(\d+)\./.exec(address)
  if (match) {
    const octet = Number(match[1])
    return octet >= 16 && octet <= 31
  }
  return false
}

export function pickPrimaryTarget<T extends { enabled: boolean; address: string }>(targets: T[]): T | null {
  const enabled = targets.filter((target) => target.enabled)
  return (
    enabled.find((target) => !isPrivateAddress(target.address)) ??
    enabled.find((target) => !isLoopbackAddress(target.address)) ??
    enabled[0] ??
    null
  )
}

export function metricTone(percent: number, warnAt = 70, badAt = 85): 'ok' | 'warn' | 'bad' {
  if (percent >= badAt) return 'bad'
  if (percent >= warnAt) return 'warn'
  return 'ok'
}

export function formatUptime(seconds: number): string {
  const total = Math.max(0, Math.floor(seconds))
  const days = Math.floor(total / 86400)
  const hours = Math.floor((total % 86400) / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  if (days > 0) return `${days}d ${hours}h ${minutes}m`
  if (hours > 0) return `${hours}h ${minutes}m`
  return `${minutes}m`
}

export function formatMs(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—'
  return `${value.toFixed(digits)} ms`
}

export function formatGb(value: number): string {
  return `${value.toFixed(1)} GB`
}

export function formatMbps(mbps: number | null | undefined): string {
  if (mbps == null || !Number.isFinite(mbps) || mbps <= 0) return '—'
  if (mbps >= 1000) return `${(mbps / 1000).toFixed(1)} Gbps`
  return `${mbps >= 10 ? mbps.toFixed(0) : mbps.toFixed(1)} Mbps`
}

export function formatClock(ts: number): string {
  return new Date(ts * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

export function formatPct(value: number | null | undefined, digits = 0): string {
  if (value == null || !Number.isFinite(value)) return '—'
  return `${value.toFixed(digits)}%`
}

export function formatCounterPair(total: number | null | undefined, recent: number | null | undefined): string {
  const tot = total == null || !Number.isFinite(total) ? 0 : Math.max(0, total)
  const rec = recent == null || !Number.isFinite(recent) ? 0 : Math.max(0, recent)
  return `${tot} tot · ${rec} rec`
}

export function formatProcessCpu(
  processPercent: number | null | undefined,
  hostShare: number | null | undefined,
  logicalCpus = 0,
): { label: string; value: string; sub?: string } {
  if (processPercent == null || !Number.isFinite(processPercent)) {
    return { label: 'Process CPU', value: '—' }
  }
  const value = `${processPercent.toFixed(1)}%`
  if (logicalCpus > 1 && hostShare != null && Number.isFinite(hostShare) && hostShare !== processPercent) {
    return { label: 'Process CPU', value, sub: `host ${hostShare.toFixed(1)}%` }
  }
  return { label: 'Process CPU', value }
}

export function formatTimestamp(tsSeconds: number | null | undefined): string {
  if (!tsSeconds) return '—'
  return new Date(tsSeconds * 1000).toLocaleString()
}

export function severityClass(severity: string): string {
  switch (severity.toUpperCase()) {
    case 'CRITICAL':
      return 'badge badge-critical'
    case 'HIGH':
      return 'badge badge-high'
    case 'MEDIUM':
      return 'badge badge-medium'
    case 'LOW':
      return 'badge badge-low'
    default:
      return 'badge badge-info'
  }
}

export interface SeriesPoint {
  t: number
  v: number
}

/** Downsample + normalize a metric list into chart series points. */
export function toSeries<T extends { ts: number }>(
  points: T[],
  pick: (point: T) => number | null,
): SeriesPoint[] {
  return points
    .map((point) => ({ t: point.ts, v: pick(point) ?? Number.NaN }))
    .filter((entry) => Number.isFinite(entry.v))
}

export function asMetricPoint(snapshot: {
  ts: number
  cpu_total: number
  ram_percent: number
  upload_bps: number
  download_bps: number
}) {
  return {
    ts: snapshot.ts,
    cpu_total: snapshot.cpu_total,
    ram_percent: snapshot.ram_percent,
    upload_bps: snapshot.upload_bps,
    download_bps: snapshot.download_bps,
  }
}

export const CHECK_LABELS: Record<string, string> = {
  app: 'Aplicação',
  local_interface: 'Interface',
  gateway: 'Gateway',
  internet: 'Internet',
  dns: 'DNS',
}
