import { useEffect, useState, type ReactNode } from 'react'
import { CHECK_LABELS, availabilityClass, healthClass } from '../lib/format'
import type { HealthCheck } from '../types/api'

export function Card({
  title,
  value,
  sub,
  tone,
  spark,
  availability,
  children,
}: {
  title: string
  value?: string
  sub?: ReactNode
  tone?: 'ok' | 'warn' | 'bad'
  spark?: ReactNode
  availability?: string
  children?: ReactNode
}) {
  const status = (availability || 'AVAILABLE').toUpperCase()
  const showAvail = status !== 'AVAILABLE'
  return (
    <div className={`card${tone ? ` card-${tone}` : ''}${showAvail ? ` card-avail-${status.toLowerCase()}` : ''}`}>
      <div className="card-title-row">
        <div className="card-title">{title}</div>
        {showAvail && <span className={`avail-badge ${availabilityClass(status)}`}>{status}</span>}
      </div>
      <div className="card-main">
        <div className="card-copy">
          {value !== undefined && <div className="card-value">{value}</div>}
          {sub !== undefined && <div className="card-sub">{sub}</div>}
        </div>
        {spark}
      </div>
      {children}
    </div>
  )
}

export function HealthBadge({ overall }: { overall?: string }) {
  const value = (overall || 'UNKNOWN').toUpperCase()
  return <span className={`health-badge ${healthClass(value)}`}>{value}</span>
}

export function Clock() {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 1000)
    return () => window.clearInterval(timer)
  }, [])
  return (
    <time className="clock" dateTime={now.toISOString()}>
      {now.toLocaleTimeString()}
    </time>
  )
}

export function Meter({ percent }: { percent: number }) {
  const clamped = Math.max(0, Math.min(100, percent))
  const tone = clamped >= 85 ? 'bad' : clamped >= 70 ? 'warn' : 'ok'
  return (
    <div className="meter" aria-hidden>
      <div className={`meter-fill meter-${tone}`} style={{ width: `${clamped}%` }} />
    </div>
  )
}

export function ConnectivityStrip({ checks }: { checks: HealthCheck[] }) {
  if (checks.length === 0) return null
  return (
    <div className="conn-strip">
      {checks.map((check) => (
        <div key={check.name} className={`conn-pill conn-${check.status.toLowerCase()}`} title={check.detail}>
          <span className="conn-name">{CHECK_LABELS[check.name] ?? check.name}</span>
          <span className="conn-status">{check.status}</span>
          <span className="conn-detail">{check.detail}</span>
        </div>
      ))}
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
  const color = clamped > 85 ? '#e85d5d' : clamped > 65 ? '#e6a23c' : '#4aa3df'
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
