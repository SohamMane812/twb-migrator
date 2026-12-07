/** fetch() stub that routes API paths to fixture responses (status + JSON body). */
import { vi } from 'vitest'

export type Route = { status: number; body: unknown } | ((init?: RequestInit) => { status: number; body: unknown })

export function mockFetch(routes: Record<string, Route>) {
  const calls: { url: string; init?: RequestInit }[] = []
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === 'string' ? input : input instanceof URL ? input.toString() : input.url
    calls.push({ url, init })
    const path = url.replace(/^https?:\/\/[^/]+/, '')
    const route = routes[`${init?.method ?? 'GET'} ${path}`]
    if (!route) return new Response(JSON.stringify({ error: { code: 'unknown_route', message: path, details: {} } }), { status: 404 })
    const r = typeof route === 'function' ? route(init) : route
    return new Response(JSON.stringify(r.body), { status: r.status, headers: { 'Content-Type': 'application/json' } })
  })
  vi.stubGlobal('fetch', fn)
  return { fn, calls }
}
