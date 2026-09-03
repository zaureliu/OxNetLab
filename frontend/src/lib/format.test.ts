import { describe, expect, it } from 'vitest'
import {
  appendBounded,
  availabilityClass,
  displayMetric,
  formatBytesPerSecond,
  formatCounterPair,
  formatMbps,
  formatMs,
  formatProcessCpu,
  formatUptime,
  healthClass,
  historyLimitForWidth,
  pickPrimaryTarget,
  pingLimitForWidth,
  severityClass,
  toSeries,
} from './format'

describe('formatBytesPerSecond', () => {
  it('formats bytes, kilobytes and megabytes', () => {
    expect(formatBytesPerSecond(0)).toBe('0 B/s')
    expect(formatBytesPerSecond(-5)).toBe('0 B/s')
    expect(formatBytesPerSecond(512)).toBe('512 B/s')
    expect(formatBytesPerSecond(2048)).toBe('2.0 KB/s')
    expect(formatBytesPerSecond(3 * 1024 * 1024)).toBe('3.0 MB/s')
  })
})

describe('formatUptime', () => {
  it('renders days, hours and minutes', () => {
    expect(formatUptime(45 * 60)).toBe('45m')
    expect(formatUptime(3 * 3600 + 5 * 60)).toBe('3h 5m')
    expect(formatUptime(2 * 86400 + 3600)).toBe('2d 1h 0m')
    expect(formatUptime(-10)).toBe('0m')
  })
})

describe('formatMs', () => {
  it('handles null and finite values', () => {
    expect(formatMs(null)).toBe('—')
    expect(formatMs(undefined)).toBe('—')
    expect(formatMs(Number.NaN)).toBe('—')
    expect(formatMs(12.34)).toBe('12.3 ms')
  })
})

describe('severityClass', () => {
  it('maps severities to badge css classes', () => {
    expect(severityClass('CRITICAL')).toBe('badge badge-critical')
    expect(severityClass('high')).toBe('badge badge-high')
    expect(severityClass('unknown')).toBe('badge badge-info')
  })
})

describe('toSeries', () => {
  it('drops non-finite values while mapping', () => {
    const input = [
      { ts: 1, cpu_total: 10 },
      { ts: 2, cpu_total: Number.NaN },
      { ts: 3, cpu_total: 30 },
    ]
    const series = toSeries(input, (point) => point.cpu_total)
    expect(series).toEqual([
      { t: 1, v: 10 },
      { t: 3, v: 30 },
    ])
  })
})

describe('appendBounded', () => {
  it('caps the array at max length and keeps the newest values', () => {
    expect(appendBounded([1, 2, 3], 4, 3)).toEqual([2, 3, 4])
    expect(appendBounded([], 1, 2)).toEqual([1])
    expect(appendBounded([1], 2, 0)).toEqual([])
  })
})

describe('pickPrimaryTarget and healthClass', () => {
  it('prefers a public enabled target', () => {
    const primary = pickPrimaryTarget([
      { enabled: true, address: '127.0.0.1', name: 'Local' },
      { enabled: true, address: '192.168.0.1', name: 'Gateway' },
      { enabled: true, address: '1.1.1.1', name: 'CF' },
      { enabled: false, address: '8.8.8.8', name: 'Off' },
    ])
    expect(primary?.address).toBe('1.1.1.1')
    expect(healthClass('HEALTHY')).toBe('health-healthy')
    expect(healthClass('critical')).toBe('health-critical')
    expect(healthClass(undefined)).toBe('health-unknown')
    expect(healthClass('INITIALIZING')).toBe('health-initializing')
  })
})

describe('formatCounterPair', () => {
  it('keeps totals and never shows a negative recent', () => {
    expect(formatCounterPair(1338, 0)).toBe('1338 tot · 0 rec')
    expect(formatCounterPair(10, 2)).toBe('10 tot · 2 rec')
    expect(formatCounterPair(null, null)).toBe('0 tot · 0 rec')
    expect(formatCounterPair(-4, -1)).toBe('0 tot · 0 rec')
  })
})

describe('formatProcessCpu', () => {
  it('labels psutil process CPU and optional host share', () => {
    expect(formatProcessCpu(9.9, 0.8, 12)).toEqual({
      label: 'Process CPU',
      value: '9.9%',
      sub: 'host 0.8%',
    })
    expect(formatProcessCpu(40.0, 40.0, 1)).toEqual({ label: 'Process CPU', value: '40.0%' })
    expect(formatProcessCpu(null, null, 12)).toEqual({ label: 'Process CPU', value: '—' })
  })
})

describe('adaptive history caps', () => {
  it('grows with viewport width but stays bounded', () => {
    expect(historyLimitForWidth(1366)).toBe(60)
    expect(historyLimitForWidth(1920)).toBe(120)
    expect(historyLimitForWidth(2560)).toBe(180)
    expect(historyLimitForWidth(3840)).toBe(240)
    expect(pingLimitForWidth(1366)).toBe(48)
    expect(pingLimitForWidth(3840)).toBe(180)
  })
})

describe('formatMbps', () => {
  it('picks Mbps or Gbps', () => {
    expect(formatMbps(null)).toBe('—')
    expect(formatMbps(100)).toBe('100 Mbps')
    expect(formatMbps(2500)).toBe('2.5 Gbps')
  })
})

describe('displayMetric availability', () => {
  it('replaces values when the metric is unavailable', () => {
    expect(displayMetric('AVAILABLE', '12.0%')).toBe('12.0%')
    expect(displayMetric('DEGRADED', '12.0%')).toBe('12.0%')
    expect(displayMetric('UNAVAILABLE', '12.0%')).toBe('UNAVAILABLE')
    expect(displayMetric('REQUIRES_ELEVATION', '12.0%')).toBe('REQUIRES_ELEVATION')
    expect(availabilityClass('UNAVAILABLE')).toBe('avail-unavailable')
    expect(availabilityClass('DEGRADED')).toBe('avail-degraded')
  })
})
