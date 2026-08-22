export interface Health {
  status: string
  app: string
  version: string
  database_ok: boolean
  collector_running: boolean
  last_cycle_ts: number | null
  timestamp: string
}

export interface DiskInfo {
  mount: string
  total_gb: number
  free_gb: number
  used_gb: number
  percent: number
}

export interface SystemSnapshot {
  ts: number
  cpu_total: number
  cpu_per_core: number[]
  cpu_freq_mhz: number | null
  ram_used_mb: number
  ram_available_mb: number
  ram_percent: number
  disks: DiskInfo[]
  disk_total_gb: number
  disk_free_gb: number
  disk_percent: number
  upload_bps: number
  download_bps: number
  uptime_seconds: number
  process_count: number
}

export interface InterfaceInfo {
  name: string
  ipv4: string[]
  ipv6: string[]
  mac: string | null
  is_up: boolean | null
  speed_mbps: number | null
  sent_bps: number
  recv_bps: number
  bytes_sent: number
  bytes_recv: number
}

export interface NetworkInfo {
  ts: number
  interfaces: InterfaceInfo[]
  upload_bps: number
  download_bps: number
}

export interface TargetStatus {
  id: number
  name: string
  address: string
  enabled: boolean
  created_at: string
  online: boolean | null
  current_latency_ms: number | null
  latency_min_ms: number | null
  latency_max_ms: number | null
  latency_avg_ms: number | null
  jitter_ms: number | null
  packet_loss_pct: number
  samples_in_window: number
  last_check_ts: number | null
  last_error: string | null
}

export interface AlertItem {
  id: number
  type: string
  severity: 'INFO' | 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'
  title: string
  description: string
  source: string
  observed_value: number | null
  threshold: number | null
  status: 'active' | 'resolved'
  acknowledged: boolean
  occurrence_count: number
  first_seen_at: string
  last_seen_at: string
  resolved_at: string | null
}

export interface DnsResult {
  id: number
  domain: string
  resolver: string
  success: boolean
  ips: string[]
  duration_ms: number | null
  error: string | null
  ts: number
}

export interface HttpEndpointStatus {
  id: number
  name: string
  url: string
  enabled: boolean
  created_at: string
  online: boolean | null
  last_status_code: number | null
  last_response_ms: number | null
  last_check_ts: number | null
  last_error: string | null
}

export interface HttpCheckResult {
  id: number
  endpoint_id: number
  url: string
  status_code: number | null
  online: boolean
  duration_ms: number | null
  error: string | null
  ts: number
}

export interface MetricPoint {
  ts: number
  cpu_total: number
  ram_percent: number
  upload_bps: number
  download_bps: number
}

export interface LatencyPoint {
  ts: number
  latency_ms: number | null
  success: boolean
}

export type SettingsMap = Record<string, string>

export interface WsEvent<T = unknown> {
  type: 'metrics' | 'targets' | 'dns' | 'http' | 'alerts' | 'pong'
  data: T
}
