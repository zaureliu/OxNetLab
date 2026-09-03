import { useEffect } from 'react'
import { NavLink, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { Clock, HealthBadge } from './components/ui'
import { useRuntime } from './context/RuntimeContext'
import { useTelemetry } from './context/TelemetryContext'
import { useFullscreen } from './hooks/useFullscreen'
import { formatUptime } from './lib/format'
import { AlertsPage } from './pages/AlertsPage'
import { DashboardPage } from './pages/DashboardPage'
import { DnsPage } from './pages/DnsPage'
import { HistoryPage } from './pages/HistoryPage'
import { HttpMonitorPage } from './pages/HttpMonitorPage'
import { MonitorPage } from './pages/MonitorPage'
import { NetworkPage } from './pages/NetworkPage'
import { SettingsPage } from './pages/SettingsPage'
import { SystemPage } from './pages/SystemPage'
import { TargetsPage } from './pages/TargetsPage'
import type { WsStatus } from './hooks/useWebSocket'

const NAV_ITEMS: { to: string; label: string }[] = [
  { to: '/', label: 'Dashboard' },
  { to: '/monitor', label: 'Monitor' },
  { to: '/system', label: 'System' },
  { to: '/network', label: 'Network' },
  { to: '/targets', label: 'Targets' },
  { to: '/dns', label: 'DNS' },
  { to: '/http-monitor', label: 'HTTP Monitor' },
  { to: '/alerts', label: 'Alerts' },
  { to: '/history', label: 'History' },
  { to: '/settings', label: 'Settings' },
]

function wsStatusClass(status: WsStatus): string {
  if (status === 'online') return 'ws-badge ws-online'
  if (status === 'connecting') return 'ws-badge ws-connecting'
  return 'ws-badge ws-offline'
}

export function App() {
  const location = useLocation()
  const navigate = useNavigate()
  const { health, snapshot, wsStatus } = useTelemetry()
  const runtime = useRuntime()
  const { active: fullscreen, toggle: toggleFullscreen } = useFullscreen()
  const isMonitor = location.pathname === '/monitor'

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'F11') {
        event.preventDefault()
        void toggleFullscreen()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [toggleFullscreen])

  const enterMonitor = () => {
    navigate('/monitor')
    void toggleFullscreen()
  }

  return (
    <div className={`app-shell${isMonitor ? ' monitor-mode' : ''}${fullscreen ? ' is-fullscreen' : ''}`}>
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-name">OxNetLab</span>
          <span className="brand-sub">
            {runtime.monitor_mode ? 'Monitor Mode · somente leitura' : 'Network Operations Lab'}
          </span>
        </div>
        <nav>
          {NAV_ITEMS.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.to === '/'}>
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-footer">
          <span className={wsStatusClass(wsStatus)}>{wsStatus.toUpperCase()}</span>
          <span className="version">
            v{health?.version ?? runtime.version}
            {health ? ` · ${health.status}` : ''}
          </span>
        </div>
      </aside>
      <div className="main-column">
        <header className="topbar">
          <HealthBadge overall={health?.overall} />
          {snapshot?.hostname && <span className="mono small">{snapshot.hostname}</span>}
          {snapshot && <span>up {formatUptime(snapshot.uptime_seconds)}</span>}
          {runtime.monitor_mode && <span className="mode-pill">READ-ONLY</span>}
          <span className="topbar-spacer" />
          <div className="topbar-meta">
            <Clock />
            <span className={wsStatusClass(wsStatus)}>{wsStatus}</span>
            <button type="button" className="ghost-btn" onClick={() => void toggleFullscreen()} title="Tela cheia (F11)">
              {fullscreen ? 'Sair tela cheia' : 'Tela cheia'}
            </button>
            <button type="button" onClick={enterMonitor}>
              Monitor Mode
            </button>
          </div>
        </header>
        <main className="content">
          <Routes>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/monitor" element={<MonitorPage />} />
            <Route path="/system" element={<SystemPage />} />
            <Route path="/network" element={<NetworkPage />} />
            <Route path="/targets" element={<TargetsPage />} />
            <Route path="/dns" element={<DnsPage />} />
            <Route path="/http-monitor" element={<HttpMonitorPage />} />
            <Route path="/alerts" element={<AlertsPage />} />
            <Route path="/history" element={<HistoryPage />} />
            <Route path="/settings" element={<SettingsPage />} />
          </Routes>
        </main>
      </div>
    </div>
  )
}
