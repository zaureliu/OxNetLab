import { describe, expect, it } from 'vitest'
import { formatBytesPerSecond, formatMs, formatUptime, severityClass, toSeries } from './format'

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
