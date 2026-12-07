/**
 * Tableau zone box model -> CSS.
 *
 * Interpretation (documented in docs/PHASE5.md):
 *  - zone-style `margin` is Tableau's *outer padding*: space inside the zone's rectangle, outside
 *    its background and border;
 *  - `padding` is *inner padding*: space between border and content;
 *  - values are pixels; anything absent stays at the browser default (no border, transparent).
 */
import type { CSSProperties } from 'react'
import type { LayoutComponent } from '../api/schemas'

type Sides = { top?: number | null; right?: number | null; bottom?: number | null; left?: number | null } | null | undefined

const n = (v: number | null | undefined) => (typeof v === 'number' && Number.isFinite(v) ? v : 0)

export function insetFromMargin(c: LayoutComponent): { top: number; right: number; bottom: number; left: number } {
  const m: Sides = c.box?.margin
  return { top: n(m?.top), right: n(m?.right), bottom: n(m?.bottom), left: n(m?.left) }
}

export function decorationStyle(c: LayoutComponent): CSSProperties {
  const box = c.box
  const s: CSSProperties = {}
  if (!box) return s
  if (box.background_color) s.backgroundColor = box.background_color
  const bw = box.border?.width
  const bs = box.border?.style ?? {}
  const bc = box.border?.color ?? {}
  for (const side of ['top', 'right', 'bottom', 'left'] as const) {
    const width = bw?.[side]
    const style = bs[side]
    if (typeof width === 'number' && width > 0 && style && style !== 'none') {
      const cap = side[0].toUpperCase() + side.slice(1)
      ;(s as Record<string, unknown>)[`border${cap}`] = `${width}px ${style} ${bc[side] ?? '#000000'}`
    }
  }
  const p: Sides = box.padding
  if (p) s.padding = `${n(p.top)}px ${n(p.right)}px ${n(p.bottom)}px ${n(p.left)}px`
  return s
}
