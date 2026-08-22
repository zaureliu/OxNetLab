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
