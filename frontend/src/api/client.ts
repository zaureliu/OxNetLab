import type {
  AlertItem,
  DnsResult,
  Health,
  HttpCheckResult,
  HttpEndpointStatus,
  LatencyPoint,
  MetricPoint,
  NetworkInfo,
  RuntimeInfo,
  SettingsMap,
  SystemSnapshot,
  TargetStatus,
} from '../types/api'

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(path, {
      headers: { 'Content-Type': 'application/json' },
      ...init,
    })
  } catch (error) {
    throw new ApiError(0, `Backend inacessível: ${String(error)}`)
  }
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`
    try {
      const body = (await response.json()) as { detail?: unknown }
      if (typeof body.detail === 'string') {
        detail = body.detail
      } else if (Array.isArray(body.detail)) {
        detail = body.detail
          .map((issue) => {
            const typed = issue as { msg?: string; loc?: unknown[] }
            const field = typed.loc?.slice(1).join('.')
            return field ? `${field}: ${typed.msg ?? 'inválido'}` : (typed.msg ?? 'inválido')
          })
          .join('; ')
      }
    } catch {
      // keep default status text when body is not JSON
    }
    throw new ApiError(response.status, detail)
  }
  if (response.status === 204) {
    return undefined as T
  }
  return (await response.json()) as T
}

function withQuery(path: string, params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== '') {
      search.set(key, String(value))
    }
  }
  const query = search.toString()
  return query ? `${path}?${query}` : path
}

export const api = {
  getRuntime: () => request<RuntimeInfo>('/api/runtime'),
  getHealth: () => request<Health>('/api/health'),

  getSystemCurrent: () => request<SystemSnapshot>('/api/system/current'),
  getSystemLatest: () => request<SystemSnapshot>('/api/system/latest'),
  getNetwork: () => request<NetworkInfo>('/api/network'),

  listTargets: () => request<TargetStatus[]>('/api/targets'),
  createTarget: (payload: { name: string; address: string; enabled?: boolean }) =>
    request<TargetStatus>('/api/targets', { method: 'POST', body: JSON.stringify(payload) }),
  updateTarget: (id: number, payload: { name?: string; address?: string; enabled?: boolean }) =>
    request<TargetStatus>(`/api/targets/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  deleteTarget: (id: number) => request<void>(`/api/targets/${id}`, { method: 'DELETE' }),
  getTargetHistory: (id: number, minutes = 60): Promise<{ points: LatencyPoint[]; count: number }> =>
    request(withQuery(`/api/targets/${id}/history`, { minutes })),

  getMetricsHistory: (minutes = 30, maxPoints = 300): Promise<{ points: MetricPoint[]; count: number }> =>
    request(withQuery('/api/metrics/history', { minutes, max_points: maxPoints })),

  listAlerts: (filters: { status?: string; severity?: string; type?: string; minutes?: number; limit?: number } = {}) =>
    request<AlertItem[]>(withQuery('/api/alerts', filters)),
  ackAlert: (id: number, acknowledged: boolean) =>
    request<AlertItem>(`/api/alerts/${id}/ack`, { method: 'POST', body: JSON.stringify({ acknowledged }) }),

  runDnsCheck: (domain: string) =>
    request<DnsResult>('/api/dns/check', { method: 'POST', body: JSON.stringify({ domain }) }),
  listDnsResults: (minutes = 1440, limit = 300) =>
    request<DnsResult[]>(withQuery('/api/dns/results', { minutes, limit })),
  getDnsDomains: () => request<{ domains: string[] }>('/api/dns/domains'),
  setDnsDomains: (domains: string[]) =>
    request<{ domains: string[] }>('/api/dns/domains', { method: 'PUT', body: JSON.stringify({ domains }) }),

  listHttpEndpoints: () => request<HttpEndpointStatus[]>('/api/http-monitor/endpoints'),
  createHttpEndpoint: (payload: { name: string; url: string }) =>
    request<HttpEndpointStatus>('/api/http-monitor/endpoints', { method: 'POST', body: JSON.stringify(payload) }),
  updateHttpEndpoint: (id: number, payload: { name?: string; url?: string; enabled?: boolean }) =>
    request<HttpEndpointStatus>(`/api/http-monitor/endpoints/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  deleteHttpEndpoint: (id: number) => request<void>(`/api/http-monitor/endpoints/${id}`, { method: 'DELETE' }),
  checkHttpEndpointNow: (id: number) =>
    request<HttpCheckResult>(`/api/http-monitor/endpoints/${id}/check`, { method: 'POST' }),
  listHttpResults: (endpointId?: number, minutes = 1440, limit = 300) =>
    request<HttpCheckResult[]>(withQuery('/api/http-monitor/results', { endpoint_id: endpointId, minutes, limit })),

  getSettings: () => request<{ values: SettingsMap }>('/api/settings'),
  updateSettings: (values: SettingsMap) =>
    request<{ values: SettingsMap }>('/api/settings', { method: 'PUT', body: JSON.stringify({ values }) }),

  exportUrl: (dataset: string, format: 'csv' | 'json', minutes = 1440) =>
    withQuery(`/api/export/${dataset}`, { format, minutes }),
}

export function buildWsUrl(): string {
  const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws'
  return `${protocol}://${window.location.host}/ws`
}
