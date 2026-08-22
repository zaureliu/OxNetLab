import type { ReactNode } from 'react'

export function Card({
  title,
  value,
  sub,
  tone,
  children,
}: {
  title: string
  value?: string
  sub?: ReactNode
  tone?: 'ok' | 'warn' | 'bad'
  children?: ReactNode
}) {
  return (
    <div className={`card${tone ? ` card-${tone}` : ''}`}>
      <div className="card-title">{title}</div>
      {value !== undefined && <div className="card-value">{value}</div>}
      {sub !== undefined && <div className="card-sub">{sub}</div>}
      {children}
    </div>
  )
}

export function StatusDot({ ok }: { ok: boolean | null }) {
  if (ok === null) return <span className="dot dot-unknown">—</span>
  return <span className={`dot ${ok ? 'dot-ok' : 'dot-bad'}`}>{ok ? 'ONLINE' : 'OFFLINE'}</span>
}

export function Badge({ label, cssClass }: { label: string; cssClass: string }) {
  return <span className={cssClass}>{label}</span>
}

export function ErrorBox({ message }: { message: string }) {
  return (
    <div className="error-box" role="alert">
      Falha na comunicação com o backend: {message}
    </div>
  )
}

export function Loading() {
  return <div className="loading">Carregando…</div>
}

export function Gauge({ percent, label }: { percent: number; label: string }) {
  const clamped = Math.max(0, Math.min(100, percent))
  const angle = (clamped / 100) * 270
  const color = clamped > 85 ? '#ef4444' : clamped > 65 ? '#f59e0b' : '#22d3ee'
  return (
    <div className="gauge">
      <svg viewBox="0 0 120 80" role="img" aria-label={`${label}: ${clamped.toFixed(0)}%`}>
        <path d="M 10 70 A 50 50 0 1 1 110 70" fill="none" stroke="#1e293b" strokeWidth="12" strokeLinecap="round" />
        <path
          d="M 10 70 A 50 50 0 1 1 110 70"
          fill="none"
          stroke={color}
          strokeWidth="12"
          strokeLinecap="round"
          strokeDasharray={`${(angle / 360) * 235} 400`}
        />
        <text x="60" y="62" textAnchor="middle" className="gauge-value">
          {clamped.toFixed(0)}%
        </text>
      </svg>
      <div className="gauge-label">{label}</div>
    </div>
  )
}
