import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { Gauge, HealthBadge, StatusDot } from './ui'

describe('Gauge', () => {
  it('shows the clamped percentage', () => {
    render(<Gauge percent={42.6} label="CPU" />)
    expect(screen.getByText('43%')).toBeTruthy()
    expect(screen.getByText('CPU')).toBeTruthy()
  })

  it('clamps out-of-range values', () => {
    render(<Gauge percent={150} label="RAM" />)
    expect(screen.getByText('100%')).toBeTruthy()
  })
})

describe('StatusDot', () => {
  it('reflects online/offline/unknown states', () => {
    const { rerender } = render(<StatusDot ok={true} />)
    expect(screen.getByText('ONLINE')).toBeTruthy()
    rerender(<StatusDot ok={false} />)
    expect(screen.getByText('OFFLINE')).toBeTruthy()
    rerender(<StatusDot ok={null} />)
    expect(screen.getByText('—')).toBeTruthy()
  })
})

describe('HealthBadge', () => {
  it('renders the overall operational state', () => {
    render(<HealthBadge overall="HEALTHY" />)
    expect(screen.getByText('HEALTHY')).toBeTruthy()
  })

  it('renders initializing without looking like a failure', () => {
    render(<HealthBadge overall="INITIALIZING" />)
    const badge = screen.getByText('INITIALIZING')
    expect(badge.className).toContain('health-initializing')
  })
})
