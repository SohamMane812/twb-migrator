import { afterEach, describe, expect, it, vi } from 'vitest'
import { barResult, dashboards, missingDataBody } from '../test/fixtures/controlled'
import { mockFetch } from '../test/mockApi'
import { api, ApiError, isApiError } from './client'

afterEach(() => vi.unstubAllGlobals())

async function caught(p: Promise<unknown>): Promise<ApiError> {
  try {
    await p
  } catch (e) {
    if (isApiError(e)) return e
    throw e
  }
  throw new Error('expected the call to fail')
}

describe('api client', () => {
  it('parses a valid dashboard list', async () => {
    mockFetch({ 'GET /api/dashboards': { status: 200, body: dashboards } })
    const r = await api.listDashboards()
    expect(r.dashboards.map((d) => d.dashboard_id)).toEqual(dashboards.dashboards.map((d) => d.dashboard_id))
  })

  it('maps a backend error body to ApiError with the backend code and details', async () => {
    mockFetch({ 'POST /api/queries/q_a/execute': { status: 424, body: missingDataBody } })
    const e = await caught(api.executeQuery('q_a', { cardId: 'c' }))
    expect(e.status).toBe(424)
    expect(e.code).toBe('missing_data_source')
    expect(Array.isArray(e.details.required_sources)).toBe(true)
  })

  it('rejects a response that does not match the contract', async () => {
    mockFetch({ 'GET /api/dashboards': { status: 200, body: { dashboards: [{ name: 'no id' }] } } })
    const e = await caught(api.listDashboards())
    expect(e.code).toBe('unexpected_response')
  })

  it('reports an unreachable backend as network_error', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('Failed to fetch'))))
    const e = await caught(api.listDashboards())
    expect(e.code).toBe('network_error')
    expect(e.status).toBe(0)
  })

  it('reports a non-JSON body as invalid_json', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('<html>', { status: 502 })))
    const e = await caught(api.listDashboards())
    expect(e.code).toBe('invalid_json')
  })

  it('reports an error status without the error envelope as unexpected_error_body', async () => {
    mockFetch({ 'GET /api/dashboards': { status: 500, body: { detail: 'boom' } } })
    const e = await caught(api.listDashboards())
    expect(e.code).toBe('unexpected_error_body')
  })

  it('POSTs parameters and card_id, never SQL', async () => {
    const { calls } = mockFetch({ 'POST /api/queries/q_a/execute': { status: 200, body: barResult } })
    await api.executeQuery('q_a', { cardId: 'dash/v1', parameters: { p: 1 } })
    const body = JSON.parse(String(calls[0].init?.body))
    expect(body).toEqual({ parameters: { p: 1 }, card_id: 'dash/v1' })
    expect(JSON.stringify(body).toLowerCase()).not.toContain('select')
  })

  it('url-encodes path ids', async () => {
    const { calls } = mockFetch({})
    await caught(api.getDashboard('a/b c'))
    expect(calls[0].url).toContain('/api/dashboards/a%2Fb%20c')
  })
})
