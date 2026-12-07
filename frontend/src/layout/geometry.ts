/**
 * Layout geometry (pure functions, no React).
 *
 * Positions come from the Phase 2 normalized layout:
 *  - with a reference canvas (fixed-size dashboards) every component has `pixels_snapped`;
 *  - without one (automatic/range sizing) only `fraction` exists and is scaled to the viewport.
 * Children are positioned relative to their parent container's box, so the DOM keeps Tableau's
 * container hierarchy instead of flattening every zone onto the canvas.
 */
import type { LayoutComponent, LayoutDashboard } from '../api/schemas'

export interface Size {
  width: number
  height: number
}

export interface Box {
  left: number
  top: number
  width: number
  height: number
}

export interface CanvasInfo extends Size {
  source: 'workbook' | 'viewport'
}

/** The dashboard's own reference canvas, or the viewport when the workbook has none. */
export function canvasFor(layout: LayoutDashboard, viewport: Size): CanvasInfo {
  const ref = layout.sizing.reference_canvas
  if (ref && ref.width > 0 && ref.height > 0) return { width: ref.width, height: ref.height, source: 'workbook' }
  return { width: Math.max(1, Math.round(viewport.width)), height: Math.max(1, Math.round(viewport.height)), source: 'viewport' }
}

/** Absolute box on the canvas, or null when the zone has no usable geometry. */
export function absoluteBox(c: LayoutComponent, canvas: CanvasInfo): Box | null {
  const px = c.geometry.pixels_snapped
  if (px && canvas.source === 'workbook') return { left: px.x, top: px.y, width: px.w, height: px.h }
  const f = c.geometry.fraction
  if (f) {
    const left = Math.round(f.x * canvas.width)
    const top = Math.round(f.y * canvas.height)
    return { left, top, width: Math.round((f.x + f.w) * canvas.width) - left, height: Math.round((f.y + f.h) * canvas.height) - top }
  }
  if (px) return { left: px.x, top: px.y, width: px.w, height: px.h }
  return null
}

/** Box relative to the parent zone's box (or the canvas for root zones). */
export function relativeBox(c: LayoutComponent, parent: LayoutComponent | null, canvas: CanvasInfo): Box | null {
  const own = absoluteBox(c, canvas)
  if (!own) return null
  if (!parent) return own
  const p = absoluteBox(parent, canvas)
  if (!p) return own
  return { left: own.left - p.left, top: own.top - p.top, width: own.width, height: own.height }
}

/** Uniform scale that fits the canvas inside the available area without distortion. */
export function fitScale(canvas: Size, available: Size): number {
  if (canvas.width <= 0 || canvas.height <= 0 || available.width <= 0 || available.height <= 0) return 1
  return Math.min(available.width / canvas.width, available.height / canvas.height)
}

/** Ids sorted by Tableau render order (later zones paint on top). */
export function byRenderOrder(ids: string[], components: Record<string, LayoutComponent>): string[] {
  return ids.filter((id) => components[id]).sort((a, b) => components[a].render_order - components[b].render_order)
}

/** Zones whose geometry could not be placed (reported, never guessed). */
export function unplaceable(layout: LayoutDashboard, canvas: CanvasInfo): string[] {
  return layout.component_order.filter((id) => {
    const c = layout.components[id]
    return c && absoluteBox(c, canvas) === null
  })
}
