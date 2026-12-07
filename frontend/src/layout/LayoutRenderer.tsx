/**
 * JSON-driven layout renderer.
 *
 * - The canvas has the workbook's reference size (or the viewport for non-fixed dashboards).
 * - Each zone is an absolutely positioned box; children are rendered INSIDE their container's
 *   box, positioned relative to it, so Tableau's container hierarchy is preserved in the DOM.
 * - Stacking follows Tableau's render order (document order: later zones paint on top).
 * - Zone margin = outer padding (inset), then border/background/padding, then the component.
 * - Content is clipped to its zone (overflow hidden), like a Tableau zone.
 */
import type { CSSProperties, MouseEvent } from 'react'
import type { LayoutComponent, LayoutDashboard } from '../api/schemas'
import { useDashboardContext } from '../dashboard/DashboardContext'
import { resolveZoneComponent } from '../registry/componentRegistry'
import { decorationStyle, insetFromMargin } from './boxStyle'
import { byRenderOrder, relativeBox, type CanvasInfo } from './geometry'

export const CANVAS_FALLBACK_BACKGROUND = '#ffffff'

function ZoneNode({ id, layout, canvas, parent }: { id: string; layout: LayoutDashboard; canvas: CanvasInfo; parent: LayoutComponent | null }) {
  const { select, selectedId, showOutlines } = useDashboardContext()
  const c = layout.components[id]
  if (!c) return null
  const box = relativeBox(c, parent, canvas)
  if (!box) return null
  const entry = resolveZoneComponent(c.component_type)
  const inset = insetFromMargin(c)
  const style: CSSProperties = { left: box.left, top: box.top, width: box.width, height: box.height, zIndex: c.render_order + 1 }
  const onClick = (e: MouseEvent) => {
    e.stopPropagation()
    select(c.component_id)
  }
  const classes = ['zone', `zone-${c.component_type}`, `zone-${c.positioning.mode}`]
  if (showOutlines) classes.push('zone-outlined')
  if (selectedId === c.component_id) classes.push('zone-selected')
  const Comp = entry.Component
  return (
    <div
      className={classes.join(' ')}
      style={style}
      data-zone-id={c.component_id}
      data-component-type={c.component_type}
      data-renderer={entry.name}
      onClick={onClick}
    >
      <div className="zone-decoration" style={{ top: inset.top, right: inset.right, bottom: inset.bottom, left: inset.left, ...decorationStyle(c) }}>
        {!entry.container && (
          <div className="zone-content">
            <Comp component={c} />
          </div>
        )}
      </div>
      {byRenderOrder(c.children, layout.components).map((child) => (
        <ZoneNode key={child} id={child} layout={layout} canvas={canvas} parent={c} />
      ))}
      {showOutlines && <span className="zone-tag">#{c.component_id} {c.component_type}</span>}
    </div>
  )
}

export function LayoutRenderer({ layout, canvas }: { layout: LayoutDashboard; canvas: CanvasInfo }) {
  const { select } = useDashboardContext()
  return (
    <div
      className="canvas"
      style={{ width: canvas.width, height: canvas.height, backgroundColor: CANVAS_FALLBACK_BACKGROUND }}
      data-canvas-source={canvas.source}
      onClick={() => select(null)}
    >
      {byRenderOrder(layout.root_ids, layout.components).map((id) => (
        <ZoneNode key={id} id={id} layout={layout} canvas={canvas} parent={null} />
      ))}
    </div>
  )
}
