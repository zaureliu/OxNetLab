import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { Sparkline } from './Sparkline'

describe('Sparkline', () => {
  it('renders a path for a series of values', () => {
    const { container } = render(<Sparkline values={[1, 4, 2, 8]} color="#4aa3df" />)
    expect(container.querySelector('path[stroke="#4aa3df"]')).not.toBeNull()
    expect(screen.getByRole('img', { name: /sparkline/i })).not.toBeNull()
  })

  it('renders an empty svg when there is no data', () => {
    const { container } = render(<Sparkline values={[]} />)
    expect(container.querySelector('path')).toBeNull()
  })

  it('draws a flat line when only one sample exists', () => {
    const { container } = render(<Sparkline values={[3]} color="#4aa3df" />)
    expect(container.querySelector('path[stroke="#4aa3df"]')).not.toBeNull()
  })

  it('drops non-finite values before drawing', () => {
    const { container } = render(<Sparkline values={[1, Number.NaN, 5, 2]} />)
    expect(container.querySelectorAll('path').length).toBeGreaterThan(0)
  })
})
