/**
 * Visualization registry: ChartSpec.kind -> renderer. Separate from the zone/layout registry,
 * so the same layout engine can host any chart library. Add a kind by adding an entry.
 */
import type { CSSProperties, ReactNode } from 'react'
import { useEffect, useMemo, useState } from 'react'
import type { ChartKind } from '../api/schemas'
import type { ChartModel } from './chartModel'
import { EChart } from './EChart'
import { toEChartsOption } from './echartsAdapter'
import { GEOGRAPHY_SOURCE, loadWorldGeometry, matchNames } from './geo'

export interface VizRenderProps {
  model: ChartModel
  label: string
}

export interface VizRenderer {
  name: string
  render: (p: VizRenderProps) => ReactNode
}

function KpiRenderer({ model }: VizRenderProps) {
  const a = model.appearance
  const value: CSSProperties = {
    fontSize: a.value_font_size_pt ? `${a.value_font_size_pt}pt` : undefined,
    fontWeight: a.value_bold === false ? 400 : 700,
  }
  return (
    <div className="kpi-row" style={{ color: a.text_color ?? undefined, backgroundColor: a.background_color ?? undefined }}>
      {model.kpis.map((k) => (
        <div className="kpi" key={k.column} data-column={k.column}>
          <div className="kpi-value" style={value}>
            {k.text}
          </div>
          <div className="kpi-caption">{k.caption}</div>
        </div>
      ))}
    </div>
  )
}

function TableRenderer({ model }: VizRenderProps) {
  const t = model.table
  if (!t) return null
  return (
    <div className="viz-table-wrap">
      <table className="viz-table">
        <thead>
          <tr>
            {t.columns.map((c) => (
              <th key={c.name}>{c.caption}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {t.rows.map((r, i) => (
            <tr key={i}>
              {r.map((v, j) => (
                <td key={j}>{v}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function EChartsRenderer({ model, label }: VizRenderProps) {
  const option = useMemo(() => toEChartsOption(model), [model])
  return <EChart option={option} label={label} />
}

function MapRenderer({ model, label }: VizRenderProps) {
  const [geo, setGeo] = useState<{ names: string[] } | { error: string } | null>(null)
  useEffect(() => {
    let live = true
    loadWorldGeometry()
      .then((names) => live && setGeo({ names }))
      .catch(() => live && setGeo({ error: 'Map shapes could not be loaded.' }))
    return () => {
      live = false
    }
  }, [])
  const option = useMemo(() => toEChartsOption(model), [model])
  if (geo === null) return <div className="viz-note">Loading map shapes…</div>
  if ('error' in geo) return <div className="viz-note viz-note-error">{geo.error}</div>
  const { unmatched } = matchNames(model.category?.values ?? [], geo.names)
  return (
    <div className="map-wrap">
      <EChart option={option} label={label} />
      <div className="map-footnote" title={GEOGRAPHY_SOURCE}>
        Shapes: Natural Earth (not Tableau)
        {unmatched.length > 0 && <span className="map-unmatched"> · {unmatched.length} unmatched: {unmatched.slice(0, 5).join(', ')}{unmatched.length > 5 ? '…' : ''}</span>}
      </div>
    </div>
  )
}

const echartsRenderer: VizRenderer = { name: 'EChartsRenderer', render: (p) => <EChartsRenderer {...p} /> }

export const vizRegistry: Partial<Record<ChartKind, VizRenderer>> = {
  kpi: { name: 'KpiRenderer', render: (p) => <KpiRenderer {...p} /> },
  table: { name: 'TableRenderer', render: (p) => <TableRenderer {...p} /> },
  bar: echartsRenderer,
  line: echartsRenderer,
  scatter: echartsRenderer,
  filled_map: { name: 'MapRenderer', render: (p) => <MapRenderer {...p} /> },
  symbol_map: { name: 'MapRenderer', render: (p) => <MapRenderer {...p} /> },
}

export function rendererFor(kind: ChartKind): VizRenderer | undefined {
  return vizRegistry[kind]
}

export function registerVizRenderer(kind: ChartKind, r: VizRenderer): void {
  vizRegistry[kind] = r
}
