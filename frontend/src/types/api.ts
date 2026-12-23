export interface HealthCheck {
  name: string
  status: 'HEALTHY' | 'WARNING' | 'CRITICAL' | 'UNKNOWN' | string
  detail: string
}

export interface Health {
  status: string
  app: string
  version: string
  database_ok: boolean
  collector_running: boolean
  last_cycle_ts: number | null
  timestamp: string
  overall?: string
  checks?: HealthCheck[]
  reasons?: string[]
  active_alert_count?: number
  monitor_mode?: boolean
}

export type MetricAvailability = 'AVAILABLE' | 'DEGRADED' | 'UNAVAILABLE' | 'REQUIRES_ELEVATION' | string

export interface AvailabilityMap {
  cpu?: MetricAvailability
  ram?: MetricAvailability
  disk?: MetricAvailability
  network?: MetricAvailability
  identity?: MetricAvailability
  process_count?: MetricAvailability
}

export interface RuntimeInfo {
  app: string
  version: string
  monitor_mode: boolean
  readonly: boolean
  frozen?: boolean
  bind_host?: string
  bind_port?: number
  started_ts?: number | null
  last_cycle_ts?: number | null
  last_cycle_duration_ms?: number | null
  ws_clients?: number
  self_cpu_percent?: number | null
  self_cpu_host_pct?: number | null
  self_rss_mb?: number | null
  collector_running?: boolean
}

export interface DiskInfo {
  mount: string
  total_gb: number
  free_gb: number
  used_gb: number
  percent: number
  read_bps?: number | null
  write_bps?: number | null
  health?: string
}

export interface ProcessInfo {
  pid: number
  name: string
  cpu_percent: number
  rss_mb: number
}

export interface MonitorEvent {
  id: string
  ts: number
  kind: string
  label: string
  severity: string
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
  hostname?: string
  os_name?: string
  active_interface?: string | null
  active_ipv4?: string | null
  bytes_sent?: number
  bytes_recv?: number
  availability?: AvailabilityMap
  thread_count?: number | null
  swap_percent?: number | null
  swap_used_mb?: number | null
  disk_read_bps?: number | null
  disk_write_bps?: number | null
  packets_sent?: number | null
  packets_recv?: number | null
  errors_in?: number | null
  errors_out?: number | null
  drops_in?: number | null
  drops_out?: number | null
  errors_in_delta?: number | null
  errors_out_delta?: number | null
  drops_in_delta?: number | null
  drops_out_delta?: number | null
  tcp_connections?: number | null
  link_speed_mbps?: number | null
  link_util_pct?: number | null
  top_processes?: ProcessInfo[]
  cycle_duration_ms?: number | null
  backend_uptime_seconds?: number | null
  self_cpu_percent?: number | null
  self_cpu_host_pct?: number | null
  self_rss_mb?: number | null
  cpu_temp_c?: number | null
  ws_clients?: number | null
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
  packets_sent?: number
  packets_recv?: number
  errors_in?: number
  errors_out?: number
  drops_in?: number
  drops_out?: number
  link_util_pct?: number | null
}

export interface NetworkInfo {
  ts: number
  interfaces: InterfaceInfo[]
  upload_bps: number
  download_bps: number
  active_interface?: string | null
  active_ipv4?: string | null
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
  latency_p95_ms?: number | null
  session_availability_pct?: number
  samples_in_window: number
  consecutive_failures?: number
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
  type: 'metrics' | 'targets' | 'dns' | 'http' | 'alerts' | 'pong' | 'health'
  data: T
}
