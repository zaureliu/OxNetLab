import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api } from './client'

afterEach(() => {
  vi.unstubAllGlobals()
})

function stubFetch(payload: unknown, status = 200) {
  const fetchStub = vi.fn().mockResolvedValue({
    ok: status >= 200 && status < 300,
    status,
    statusText: status === 409 ? 'Conflict' : 'Error',
    json: async () => payload,
  })
  vi.stubGlobal('fetch', fetchStub)
  return fetchStub
}

describe('api client request paths', () => {
  it('requests runtime identity', async () => {
    const fetchStub = stubFetch({ app: 'OxNetLab', version: '1.2.0', monitor_mode: true, readonly: true })
    const body = await api.getRuntime()
    expect(fetchStub.mock.calls[0][0]).toBe('/api/runtime')
    expect(body.monitor_mode).toBe(true)
  })

  it('builds export url with query params', () => {
    const url = api.exportUrl('metrics', 'csv', 120)
    expect(url).toContain('/api/export/metrics')
    expect(url).toContain('format=csv')
    expect(url).toContain('minutes=120')
  })

  it('omits empty filter params in alerts listing', async () => {
    const fetchStub = stubFetch([])
    await api.listAlerts({ status: 'active', severity: '', type: undefined })
    const requestedUrl = String(fetchStub.mock.calls[0][0])
    expect(requestedUrl).toContain('status=active')
    expect(requestedUrl).not.toContain('severity=')
    expect(requestedUrl).not.toContain('type=')
  })

  it('sends POST body for target creation', async () => {
    const fetchStub = stubFetch({ id: 7 }, 201)
    await api.createTarget({ name: 'X', address: '127.0.0.1' })
    const [url, init] = fetchStub.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/targets')
    expect(init.method).toBe('POST')
    expect(JSON.parse(String(init.body))).toEqual({ name: 'X', address: '127.0.0.1' })
  })
})

describe('api error translation', () => {
  it('surfaces backend detail string with status code', async () => {
    stubFetch({ detail: 'A target named "X" already exists.' }, 409)
    const promise = api.createTarget({ name: 'X', address: '127.0.0.1' })
    await expect(promise).rejects.toMatchObject({
      status: 409,
      message: 'A target named "X" already exists.',
    })
  })

  it('joins pydantic validation issues', async () => {
    stubFetch(
      { detail: [{ loc: ['body', 'name'], msg: 'String should have at least 1 character' }] },
      422,
    )
    await expect(api.createTarget({ name: '', address: '' })).rejects.toMatchObject({
      status: 422,
      message: 'name: String should have at least 1 character',
    })
  })

  it('wraps network-level failures as ApiError with status 0', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('fetch failed')))
    await expect(api.getHealth()).rejects.toBeInstanceOf(ApiError)
    try {
      await api.getHealth()
      expect.unreachable()
    } catch (error) {
      expect((error as ApiError).status).toBe(0)
      expect((error as ApiError).message).toContain('Backend inacessível')
    }
  })
})
