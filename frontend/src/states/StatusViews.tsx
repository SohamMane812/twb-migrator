/** Card-level status views. None of them shows data that the API did not return. */
import type { ApiError } from '../api/client'
import type { ChartSpec } from '../api/schemas'

export function LoadingView() {
  return (
    <div className="status status-loading" role="status">
      <span className="spinner" aria-hidden="true" /> Loading data…
    </div>
  )
}

export function EmptyView() {
  return <div className="status status-empty">No rows for the current filters.</div>
}

export function MissingDataView({ error }: { error: ApiError }) {
  const sources = Array.isArray(error.details.required_sources)
    ? (error.details.required_sources as { table?: string; state?: string }[])
    : []
  return (
    <div className="status status-missing" role="note" data-state="missing_data">
      <div className="status-title">Data not available</div>
      <div className="status-text">The workbook structure is real; its source data has not been supplied.</div>
      {sources.length > 0 && (
        <ul className="status-list">
          {sources.map((s, i) => (
            <li key={i}>
              <code>{s.table}</code> — {s.state}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export function SchemaMismatchView({ error }: { error: ApiError }) {
  return (
    <div className="status status-error" role="alert" data-state="schema_mismatch">
      <div className="status-title">Supplied data does not match the workbook</div>
      <div className="status-text">{error.message}</div>
    </div>
  )
}

export function UnsupportedView({ reasons }: { reasons: string[] }) {
  return (
    <div className="status status-unsupported" role="note" data-state="unsupported">
      <div className="status-title">Not reproduced</div>
      <ul className="status-list">
        {reasons.map((r, i) => (
          <li key={i}>{r}</li>
        ))}
      </ul>
    </div>
  )
}

export function UnresolvedView({ spec }: { spec: ChartSpec }) {
  const reasons = [...spec.inference.evidence.slice(0, 3), ...spec.inference.caveats]
  return (
    <div className="status status-unsupported" role="note" data-state="unresolved">
      <div className="status-title">Visualization not resolved</div>
      <div className="status-text">Rule: {spec.inference.rule}</div>
      <ul className="status-list">
        {reasons.map((r, i) => (
          <li key={i}>{r}</li>
        ))}
      </ul>
    </div>
  )
}

export function ErrorView({ error }: { error: ApiError | Error }) {
  const code = 'code' in error ? (error as ApiError).code : 'error'
  return (
    <div className="status status-error" role="alert" data-state="error">
      <div className="status-title">Could not render ({code})</div>
      <div className="status-text">{error.message}</div>
    </div>
  )
}
