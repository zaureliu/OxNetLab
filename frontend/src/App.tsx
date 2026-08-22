import { NavLink, Route, Routes } from 'react-router-dom'
import { api } from './api/client'
import { usePolling } from './hooks/usePolling'
import { useWebSocket, type WsStatus } from './hooks/useWebSocket'
import { AlertsPage } from './pages/AlertsPage'
import { DashboardPage } from './pages/DashboardPage'
import { DnsPage } from './pages/DnsPage'
import { HistoryPage } from './pages/HistoryPage'
import { HttpMonitorPage } from './pages/HttpMonitorPage'
import { NetworkPage } from './pages/NetworkPage'
import { SettingsPage } from './pages/SettingsPage'
import { SystemPage } from './pages/SystemPage'
import { TargetsPage } from './pages/TargetsPage'

const NAV_ITEMS: { to: string; label: string }[] = [
  { to: '/', label: 'Dashboard' },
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
  const { status } = useWebSocket()
  const health = usePolling(api.getHealth, 5000)

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-name">OxNetLab</span>
          <span className="brand-sub">Network Operations Lab</span>
        </div>
        <nav>
          {NAV_ITEMS.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.to === '/'}>
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-footer">
          <span className={wsStatusClass(status)}>{status.toUpperCase()}</span>
          <span className="version">
            v{health.data?.version ?? '?'}
            {health.data ? ` · ${health.data.status}` : ''}
          </span>
        </div>
      </aside>
      <main className="content">
        <Routes>
          <Route path="/" element={<DashboardPage />} />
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
  )
}
