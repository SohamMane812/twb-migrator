/** App shell: dashboard discovery (GET /api/dashboards) and selection. */
import { useEffect, useState } from 'react'
import { api, ApiError, isApiError } from './api/client'
import type { DashboardSummary } from './api/schemas'
import { DashboardView } from './dashboard/DashboardView'
import { ErrorView } from './states/StatusViews'

function labelFor(d: DashboardSummary): string {
  const tag = d.data_label === 'synthetic-fixture' ? 'SYNTHETIC' : d.cards_execution_ready === 0 ? 'metadata only' : 'data'
  return `${d.name} — ${d.workbook_file} [${tag}]`
}

function initialSelection(): string | null {
  const m = /^#\/d\/(.+)$/.exec(window.location.hash)
  return m ? decodeURIComponent(m[1]) : null
}

export function App() {
  const [list, setList] = useState<DashboardSummary[] | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [selected, setSelected] = useState<string | null>(initialSelection)

  useEffect(() => {
    api
      .listDashboards()
      .then((r) => setList(r.dashboards))
      .catch((e: unknown) => setError(isApiError(e) ? e : new ApiError({ status: 0, code: 'client_error', message: String(e), path: '/api/dashboards' })))
  }, [])

  const choose = (id: string) => {
    setSelected(id || null)
    window.location.hash = id ? `#/d/${encodeURIComponent(id)}` : ''
  }
  const current = list?.find((d) => d.dashboard_id === selected) ?? null

  return (
    <div className="app">
      <header className="app-header">
        <div className="brand">TWB Migrator · dashboard renderer</div>
        {list && (
          <label className="picker">
            Dashboard{' '}
            <select value={current?.dashboard_id ?? ''} onChange={(e) => choose(e.target.value)} aria-label="Dashboard">
              <option value="">Select a dashboard…</option>
              {list.map((d) => (
                <option key={d.dashboard_id} value={d.dashboard_id}>
                  {labelFor(d)}
                </option>
              ))}
            </select>
          </label>
        )}
      </header>
      <main className="app-main">
        {error && <ErrorView error={error} />}
        {!error && !list && <div className="page-status">Loading dashboards…</div>}
        {list && list.length === 0 && <div className="page-status">The backend serves no dashboards. Check backend_config.json.</div>}
        {list && list.length > 0 && !current && (
          <div className="page-status">
            <p>{list.length} dashboard(s) available. Choose one above.</p>
            <ul className="dash-list">
              {list.map((d) => (
                <li key={d.dashboard_id}>
                  <button type="button" onClick={() => choose(d.dashboard_id)}>
                    {labelFor(d)}
                  </button>{' '}
                  <span className="muted">
                    {d.cards} cards · {d.cards_execution_ready} executable now
                  </span>
                </li>
              ))}
            </ul>
          </div>
        )}
        {current && <DashboardView key={current.dashboard_id} summary={current} />}
      </main>
    </div>
  )
}
