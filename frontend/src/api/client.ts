/**
 * Typed API client for the Phase 4/5 backend.
 *
 * - Only the documented endpoints are called; SQL is never sent from the browser.
 * - Every response is validated (schemas.ts). Failures become ApiError with a stable `code`:
 *   backend error codes (missing_data_source, unsupported_query, ...) are passed through;
 *   client-side problems use network_error / invalid_json / unexpected_response.
 */
import type { z } from 'zod'
import { apiBaseUrl } from '../config'
import {
  CardsResponseSchema,
  ChartSpecsResponseSchema,
  DashboardDetailSchema,
  DashboardListSchema,
  ErrorBodySchema,
  ExecuteResponseSchema,
  type CardsResponse,
  type ChartSpecsResponse,
  type DashboardDetail,
  type DashboardList,
  type ExecuteResponse,
} from './schemas'

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details: Record<string, unknown>
  readonly path: string

  constructor(opts: { status: number; code: string; message: string; details?: Record<string, unknown>; path: string }) {
    super(opts.message)
    this.name = 'ApiError'
    this.status = opts.status
    this.code = opts.code
    this.details = opts.details ?? {}
    this.path = opts.path
  }
}

export function isApiError(e: unknown): e is ApiError {
  return e instanceof ApiError
}

export function apiUrl(path: string): string {
  return `${apiBaseUrl()}${path}`
}

async function request<S extends z.ZodTypeAny>(path: string, schema: S, init?: RequestInit): Promise<z.infer<S>> {
  let res: Response
  try {
    res = await fetch(apiUrl(path), {
      ...init,
      headers: { Accept: 'application/json', ...(init?.body ? { 'Content-Type': 'application/json' } : {}) },
    })
  } catch {
    throw new ApiError({
      status: 0,
      code: 'network_error',
      message: 'The backend could not be reached. Is it running on http://127.0.0.1:8000?',
      path,
    })
  }
  let json: unknown
  try {
    json = await res.json()
  } catch {
    throw new ApiError({ status: res.status, code: 'invalid_json', message: `${path} did not return JSON`, path })
  }
  if (!res.ok) {
    const err = ErrorBodySchema.safeParse(json)
    if (err.success) {
      throw new ApiError({
        status: res.status,
        code: err.data.error.code,
        message: err.data.error.message,
        details: err.data.error.details,
        path,
      })
    }
    throw new ApiError({ status: res.status, code: 'unexpected_error_body', message: `HTTP ${res.status} from ${path}`, path })
  }
  const parsed = schema.safeParse(json)
  if (!parsed.success) {
    throw new ApiError({
      status: res.status,
      code: 'unexpected_response',
      message: `The response from ${path} does not match the expected contract`,
      details: { issues: parsed.error.issues.slice(0, 5).map((i) => ({ path: i.path.join('.'), message: i.message })) },
      path,
    })
  }
  return parsed.data
}

const enc = encodeURIComponent

export const api = {
  listDashboards: (): Promise<DashboardList> => request('/api/dashboards', DashboardListSchema),
  getDashboard: (id: string): Promise<DashboardDetail> => request(`/api/dashboards/${enc(id)}`, DashboardDetailSchema),
  getCards: (id: string): Promise<CardsResponse> => request(`/api/dashboards/${enc(id)}/cards`, CardsResponseSchema),
  getChartSpecs: (id: string): Promise<ChartSpecsResponse> =>
    request(`/api/dashboards/${enc(id)}/chart-specs`, ChartSpecsResponseSchema),
  executeQuery: (queryId: string, opts: { cardId?: string; parameters?: Record<string, unknown> } = {}): Promise<ExecuteResponse> =>
    request(`/api/queries/${enc(queryId)}/execute`, ExecuteResponseSchema, {
      method: 'POST',
      body: JSON.stringify({ parameters: opts.parameters ?? {}, ...(opts.cardId ? { card_id: opts.cardId } : {}) }),
    }),
}

export type Api = typeof api
