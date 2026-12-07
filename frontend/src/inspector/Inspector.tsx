/**
 * Traceability inspector for the selected zone:
 * TWB zone -> normalized component -> worksheet -> ChartSpec -> query -> API response -> React component.
 */
import type { ReactNode } from 'react'
import { apiUrl } from '../api/client'
import { useDashboardContext } from '../dashboard/DashboardContext'
import { specForComponent } from '../dashboard/model'
import { resolveZoneComponent } from '../registry/componentRegistry'

function Row({ k, children }: { k: string; children: ReactNode }) {
  return (
    <div className="insp-row">
      <div className="insp-k">{k}</div>
      <div className="insp-v">{children}</div>
    </div>
  )
}

function Step({ n, title, children }: { n: number; title: string; children: ReactNode }) {
  return (
    <section className="insp-step">
      <h3>
        <span className="insp-n">{n}</span> {title}
      </h3>
      {children}
    </section>
  )
}

const rect = (r?: { x: number; y: number; w: number; h: number } | null) => (r ? `x ${r.x} · y ${r.y} · w ${r.w} · h ${r.h}` : '—')

export function Inspector({ onClose }: { onClose: () => void }) {
  const { model, selectedId, cardStatus } = useDashboardContext()
  const c = selectedId ? model.detail.layout.components[selectedId] : undefined
  if (!c) return null
  const entry = resolveZoneComponent(c.component_type)
  const { card, spec } = specForComponent(model, c)
  const status = card ? cardStatus[card.card_id] : undefined
  const control = model.controlByComponent[c.component_id]
  let n = 0
  return (
    <aside className="inspector" aria-label="Zone inspector">
      <div className="insp-head">
        <strong>Zone #{c.component_id}</strong>
        <button type="button" onClick={onClose} aria-label="Close inspector">
          ×
        </button>
      </div>
      <Step n={++n} title="TWB zone (Phase 1)">
        <Row k="Tableau kind">{c.tableau_kind}</Row>
        <Row k="XML source">
          <code>
            {c.source.xpath}
            {c.source.line ? ` (line ${c.source.line})` : ''}
          </code>
        </Row>
        <Row k="Raw geometry">{rect(c.geometry.raw)}</Row>
      </Step>
      <Step n={++n} title="Normalized component (Phase 2)">
        <Row k="Type">{c.component_type}</Row>
        <Row k="Positioning">
          {c.positioning.mode} ({c.positioning.evidence_level})
        </Row>
        <Row k="Parent">{c.parent_id ?? 'canvas'}</Row>
        <Row k="Pixels">{rect(c.geometry.pixels_snapped)}</Row>
        <Row k="Render order">{c.render_order}</Row>
      </Step>
      {card && (
        <Step n={++n} title="Card → worksheet (Phase 3/4)">
          <Row k="Card id">
            <code>{card.card_id}</code>
          </Row>
          <Row k="Worksheet">
            {card.worksheet} <code>{card.worksheet_id}</code>
          </Row>
        </Step>
      )}
      {spec && (
        <Step n={++n} title="ChartSpec (Phase 5)">
          <Row k="Kind">
            {spec.kind} · {spec.inference.resolution} · confidence {spec.inference.confidence}
          </Row>
          <Row k="Rule">{spec.inference.rule}</Row>
          <Row k="Evidence">
            <ul>
              {spec.inference.evidence.map((e, i) => (
                <li key={i}>{e}</li>
              ))}
            </ul>
          </Row>
          {spec.inference.caveats.length > 0 && (
            <Row k="Caveats">
              <ul>
                {spec.inference.caveats.map((e, i) => (
                  <li key={i}>{e}</li>
                ))}
              </ul>
            </Row>
          )}
          {spec.fallbacks.length > 0 && (
            <Row k="Fallback styles">
              <ul>
                {spec.fallbacks.map((e, i) => (
                  <li key={i}>{e}</li>
                ))}
              </ul>
            </Row>
          )}
        </Step>
      )}
      {card?.query_id && (
        <Step n={++n} title="Query → API response (Phase 3/4)">
          <Row k="Query id">
            <a href={apiUrl(`/api/queries/${encodeURIComponent(card.query_id)}/metadata`)} target="_blank" rel="noreferrer">
              <code>{card.query_id}</code>
            </a>
          </Row>
          <Row k="Status">
            {status ? `${status.state}${status.httpStatus ? ` (HTTP ${status.httpStatus})` : ''}` : 'not requested yet'}
          </Row>
          {status?.errorCode && <Row k="Error code">{status.errorCode}</Row>}
          {status?.rowCount !== null && status?.rowCount !== undefined && <Row k="Rows">{status.rowCount}</Row>}
          {status?.synthetic !== null && status?.synthetic !== undefined && <Row k="Synthetic">{status.synthetic ? 'yes' : 'no'}</Row>}
        </Step>
      )}
      {control && (
        <Step n={++n} title="Control (preview only)">
          <Row k="Binds">
            <ul>
              {control.runtime_parameters.map((p) => (
                <li key={p.name}>
                  <code>{p.name}</code> = {JSON.stringify(p.default)}
                </li>
              ))}
            </ul>
          </Row>
          <Row k="Affects cards">{control.affects_card_ids.length}</Row>
        </Step>
      )}
      <Step n={++n} title="React component">
        <Row k="Zone renderer">{entry.name}</Row>
        {status?.renderer && <Row k="Chart renderer">{status.renderer}</Row>}
      </Step>
    </aside>
  )
}
