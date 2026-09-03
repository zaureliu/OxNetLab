interface SparklineProps {
  values: number[]
  width?: number
  height?: number
  color?: string
  fill?: boolean
}

export function Sparkline({ values, width = 120, height = 28, color = '#4aa3df', fill = true }: SparklineProps) {
  const finite = values.filter((value) => Number.isFinite(value))
  if (finite.length === 0) {
    return (
      <svg
        className="sparkline"
        width={width}
        height={height}
        aria-hidden
        viewBox={`0 0 ${width} ${height}`}
        preserveAspectRatio="none"
      />
    )
  }
  if (finite.length === 1) {
    finite.push(finite[0])
  }

  const min = Math.min(...finite)
  const max = Math.max(...finite)
  const span = max - min || 1
  const coords = finite.map((value, index) => {
    const x = (index / (finite.length - 1)) * width
    const y = height - 1 - ((value - min) / span) * (height - 2)
    return [x, y] as const
  })
  const line = coords.map((point, index) => `${index === 0 ? 'M' : 'L'}${point[0].toFixed(1)},${point[1].toFixed(1)}`).join(' ')
  const area = `${line} L${width},${height} L0,${height} Z`

  return (
    <svg
      className="sparkline"
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      preserveAspectRatio="none"
      role="img"
      aria-label="sparkline"
    >
      {fill && <path d={area} fill={color} opacity="0.14" />}
      <path d={line} fill="none" stroke={color} strokeWidth="1.5" strokeLinejoin="round" strokeLinecap="round" />
    </svg>
  )
}
