/** One dashboard: data banner, toolbar (actual size / fit to window, outlines), canvas and inspector. */
import { useCallback, useMemo, useState } from 'react'
import type { DashboardSummary } from '../api/schemas'
import { Inspector } from '../inspector/Inspector'
import { canvasFor, fitScale, unplaceable } from '../layout/geometry'
import { LayoutRenderer } from '../layout/LayoutRenderer'
import { useElementSize } from '../layout/useElementSize'
import { ErrorView } from '../states/StatusViews'
import { DashboardContext, type CardStatus, type DashboardContextValue } from './DashboardContext'
import { DataBanner } from './DataBanner'
import type { DashboardModel } from './model'
import { useDashboard } from './useDashboard'

const VIEWPORT_PADDING = 32

export function DashboardView({ summary }: { summary: DashboardSummary }) {
  const load = useDashboard(summary.dashboard_id)
  if (load.status === 'loading') return <div className="page-status">Loading dashboard…</div>
  if (load.status === 'error') return <ErrorView error={load.error} />
  return <LoadedDashboard key={summary.dashboard_id} summary={summary} model={load.model} />
}

function LoadedDashboard({ summary, model }: { summary: DashboardSummary; model: DashboardModel }) {
  const [selectedId, select] = useState<string | null>(null)
  const [cardStatus, setCardStatus] = useState<Record<string, CardStatus>>({})
  const [zoom, setZoom] = useState<'actual' | 'fit'>('actual')
  const [showOutlines, setShowOutlines] = useState(false)
  const [viewportRef, viewport] = useElementSize<HTMLDivElement>()
  const reportCard = useCallback((id: string, s: CardStatus) => setCardStatus((prev) => ({ ...prev, [id]: s })), [])

  const layout = model.detail.layout
  const available = { width: Math.max(0, viewport.width - VIEWPORT_PADDING), height: Math.max(0, viewport.height - VIEWPORT_PADDING) }
  const canvas = canvasFor(layout, available)
  const scale = zoom === 'fit' ? fitScale(canvas, available) : 1
  const missing = unplaceable(layout, canvas)

  const ctx: DashboardContextValue = useMemo(
    () => ({ model, selectedId, select, cardStatus, reportCard, showOutlines }),
    [model, selectedId, cardStatus, reportCard, showOutlines],
  )

  return (
    <DashboardContext.Provider value={ctx}>
      <DataBanner summary={summary} />
      <div className="toolbar" role="toolbar">
        <span className="toolbar-info">
          {model.name} · {canvas.source === 'workbook' ? `${canvas.width} × ${canvas.height} px (from the workbook)` : 'no fixed size: fills the window'}
          {' · '}
          {Object.keys(layout.components).length} zones
        </span>
        <div className="seg">
          <button type="button" aria-pressed={zoom === 'actual'} onClick={() => setZoom('actual')}>
            Actual size
          </button>
          <button type="button" aria-pressed={zoom === 'fit'} onClick={() => setZoom('fit')} disabled={canvas.source !== 'workbook'}>
            Fit to window
          </button>
        </div>
        <label className="toggle">
          <input type="checkbox" checked={showOutlines} onChange={(e) => setShowOutlines(e.target.checked)} /> Zone outlines
        </label>
        {zoom === 'fit' && <span className="toolbar-info">{Math.round(scale * 100)}%</span>}
      </div>
      {missing.length > 0 && (
        <div className="banner banner-warning">Zones without usable geometry (not drawn): {missing.map((m) => `#${m}`).join(', ')}</div>
      )}
      <div className="workspace">
        <div className="viewport" ref={viewportRef}>
          <div className="canvas-frame" style={{ width: canvas.width * scale, height: canvas.height * scale }}>
            <div className="canvas-scale" style={{ width: canvas.width, height: canvas.height, transform: `scale(${scale})` }}>
              <LayoutRenderer layout={layout} canvas={canvas} />
            </div>
          </div>
        </div>
        {selectedId && <Inspector onClose={() => select(null)} />}
      </div>
    </DashboardContext.Provider>
  )
}
