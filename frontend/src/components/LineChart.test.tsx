import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { ChartLegend, LineChart } from './LineChart'

const SERIES = [
  {
    name: 'CPU %',
    color: '#22d3ee',
    points: [
      { t: 1000, v: 10 },
      { t: 2000, v: 40 },
      { t: 3000, v: 20 },
    ],
  },
]

describe('LineChart', () => {
  it('renders an svg path for provided series data', () => {
    const { container } = render(<LineChart series={SERIES} />)
    expect(container.querySelector('path[stroke="#22d3ee"]')).not.toBeNull()
    expect(screen.getByRole('img', { name: /gráfico/i })).not.toBeNull()
  })

  it('shows the waiting message when there is no data yet', () => {
    render(<LineChart series={[]} />)
    expect(screen.getByText(/sem dados ainda/i)).toBeTruthy()
  })

  it('uses formatValue for axis ticks', () => {
    render(<LineChart series={SERIES} formatValue={(value) => `${Math.round(value)}u`} />)
    expect(screen.getAllByText(/u$/).length).toBeGreaterThan(0)
  })
})

describe('ChartLegend', () => {
  it('lists series names with swatches', () => {
    render(<ChartLegend series={SERIES} />)
    expect(screen.getByText('CPU %')).toBeTruthy()
  })
})
