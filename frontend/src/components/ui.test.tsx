import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { Gauge, StatusDot } from './ui'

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
