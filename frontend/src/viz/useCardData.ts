/**
 * Fetch one card's data through POST /api/queries/{query_id}/execute and classify the outcome.
 * Phase 5 always sends the default parameters (an empty object); controls are preview-only.
 */
import { useEffect, useState } from 'react'
import { api, ApiError, isApiError } from '../api/client'
import type { ExecuteResponse } from '../api/schemas'

export type CardDataState =
  | { state: 'idle' }
  | { state: 'loading' }
  | { state: 'success'; result: ExecuteResponse }
  | { state: 'empty'; result: ExecuteResponse }
  | { state: 'missing_data'; error: ApiError }
  | { state: 'schema_mismatch'; error: ApiError }
  | { state: 'unsupported'; error: ApiError }
  | { state: 'error'; error: ApiError }

export function classifyError(e: ApiError): CardDataState {
  if (e.code === 'missing_data_source') return { state: 'missing_data', error: e }
  if (e.code === 'schema_mismatch') return { state: 'schema_mismatch', error: e }
  if (e.code === 'unsupported_query') return { state: 'unsupported', error: e }
  return { state: 'error', error: e }
}

export function useCardData(queryId: string | null | undefined, cardId: string | undefined, enabled: boolean): CardDataState {
  const [s, setS] = useState<CardDataState>({ state: 'idle' })
  useEffect(() => {
    if (!enabled || !queryId) {
      setS({ state: 'idle' })
      return
    }
    let live = true
    setS({ state: 'loading' })
    api
      .executeQuery(queryId, { cardId, parameters: {} })
      .then((result) => {
        if (live) setS(result.row_count === 0 ? { state: 'empty', result } : { state: 'success', result })
      })
      .catch((e: unknown) => {
        if (!live) return
        if (isApiError(e)) setS(classifyError(e))
        else setS({ state: 'error', error: new ApiError({ status: 0, code: 'client_error', message: String(e), path: String(queryId) }) })
      })
    return () => {
      live = false
    }
  }, [queryId, cardId, enabled])
  return s
}
