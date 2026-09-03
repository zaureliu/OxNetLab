import { useEffect, useRef, useState } from 'react'
import type { SeriesPoint } from '../lib/format'

interface Series {
  name: string
  color: string
  points: SeriesPoint[]
}

interface LineChartProps {
  series: Series[]
  height?: number
  unit?: string
  maxDecimals?: number
  formatValue?: (value: number) => string
}

export function LineChart({
  series,
  height = 180,
  unit = '',
  maxDecimals = 1,
  formatValue,
}: LineChartProps) {
  const hostRef = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(640)

  useEffect(() => {
    const node = hostRef.current
    if (!node) return
    const apply = () => {
      const next = Math.max(240, Math.floor(node.getBoundingClientRect().width))
      setWidth((previous) => (previous === next ? previous : next))
    }
    apply()
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(apply)
    observer.observe(node)
    return () => observer.disconnect()
  }, [])

  const padding = { top: 12, right: 12, bottom: 22, left: formatValue ? 62 : 46 }
  const innerWidth = width - padding.left - padding.right
  const innerHeight = height - padding.top - padding.bottom

  const allValues = series.flatMap((line) => line.points.map((point) => point.v))
  if (allValues.length === 0) {
    return (
      <div ref={hostRef} className="chart-host">
        <div className="chart-empty">Sem dados ainda — aguardando coleta…</div>
      </div>
    )
  }

  let minT = Infinity
  let maxT = -Infinity
  for (const line of series) {
    for (const point of line.points) {
      if (point.t < minT) minT = point.t
      if (point.t > maxT) maxT = point.t
    }
  }
  if (minT === maxT) {
    minT -= 1
    maxT += 1
  }

  const rawMaxV = Math.max(...allValues)
  const maxValue = rawMaxV <= 0 ? 100 : rawMaxV * 1.15

  const x = (t: number) => padding.left + ((t - minT) / (maxT - minT)) * innerWidth
  const y = (v: number) => padding.top + innerHeight - (Math.max(0, v) / maxValue) * innerHeight

  const gridLines = [0, 0.25, 0.5, 0.75, 1]

  return (
    <div ref={hostRef} className="chart-host">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="line-chart"
        role="img"
        aria-label="gráfico de série temporal"
      >
        {gridLines.map((fraction) => {
          const value = maxValue * (1 - fraction)
          return (
            <g key={fraction}>
              <line x1={padding.left} x2={width - padding.right} y1={y(value)} y2={y(value)} className="chart-grid" />
              <text x={padding.left - 6} y={y(value) + 3} textAnchor="end" className="chart-label">
                {formatValue
                  ? formatValue(value)
                  : `${value >= 100 ? value.toFixed(0) : value.toFixed(maxDecimals)}${unit}`}
              </text>
            </g>
          )
        })}
        {series.map((line) => {
          if (line.points.length === 0) return null
          const path = line.points
            .map((point, index) => `${index === 0 ? 'M' : 'L'}${x(point.t).toFixed(1)},${y(point.v).toFixed(1)}`)
            .join(' ')
          return <path key={line.name} d={path} fill="none" stroke={line.color} strokeWidth="2" strokeLinejoin="round" />
        })}
        <text x={padding.left} y={height - 6} className="chart-label">
          {new Date(minT * 1000).toLocaleTimeString()}
        </text>
        <text x={width - padding.right} y={height - 6} textAnchor="end" className="chart-label">
          {new Date(maxT * 1000).toLocaleTimeString()}
        </text>
      </svg>
    </div>
  )
}

export function ChartLegend({ series }: { series: { name: string; color: string }[] }) {
  return (
    <div className="chart-legend">
      {series.map((line) => (
        <span key={line.name} className="legend-item">
          <span className="legend-swatch" style={{ backgroundColor: line.color }} />
          {line.name}
        </span>
      ))}
    </div>
  )
}
