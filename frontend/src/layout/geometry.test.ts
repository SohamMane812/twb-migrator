import { describe, expect, it } from 'vitest'
import type { LayoutDashboard } from '../api/schemas'
import { detail } from '../test/fixtures/controlled'
import { absoluteBox, byRenderOrder, canvasFor, fitScale, relativeBox, unplaceable } from './geometry'

const layout = detail.layout
const comps = layout.components

describe('geometry', () => {
  it('uses the workbook reference canvas when present', () => {
    expect(canvasFor(layout, { width: 999, height: 999 })).toEqual({ width: 400, height: 300, source: 'workbook' })
  })

  it('falls back to the viewport when the workbook has no fixed size', () => {
    const auto: LayoutDashboard = { ...layout, sizing: { mode: 'automatic', reference_canvas: null, reference_source: null } }
    expect(canvasFor(auto, { width: 800.4, height: 600.6 })).toEqual({ width: 800, height: 601, source: 'viewport' })
  })

  it('places a zone at its snapped pixels on a workbook canvas', () => {
    const canvas = canvasFor(layout, { width: 0, height: 0 })
    expect(absoluteBox(comps.v1, canvas)).toEqual({ left: 100, top: 0, width: 300, height: 200 })
  })

  it('scales fractions on a viewport canvas, with edges rounded so neighbours stay flush', () => {
    const canvas = { width: 800, height: 600, source: 'viewport' as const }
    const v = absoluteBox(comps.v1, canvas)!
    const t = absoluteBox(comps.t1, canvas)!
    expect(v).toEqual({ left: 200, top: 0, width: 600, height: 400 })
    expect(t.top).toBe(v.top + v.height)
  })

  it('positions children relative to their parent container', () => {
    const canvas = canvasFor(layout, { width: 0, height: 0 })
    const shifted = { ...comps.c1, geometry: { ...comps.c1.geometry, pixels_snapped: { x: 10, y: 20, w: 100, h: 280 } } }
    expect(relativeBox(comps.f1, shifted, canvas)).toEqual({ left: -10, top: 130, width: 100, height: 150 })
    expect(relativeBox(comps.v1, null, canvas)).toEqual(absoluteBox(comps.v1, canvas))
  })

  it('fits uniformly without distortion', () => {
    expect(fitScale({ width: 400, height: 300 }, { width: 200, height: 300 })).toBe(0.5)
    expect(fitScale({ width: 400, height: 300 }, { width: 0, height: 300 })).toBe(1)
  })

  it('sorts by Tableau render order', () => {
    expect(byRenderOrder(['x1', 'c1', 'v1', 'missing'], comps)).toEqual(['c1', 'v1', 'x1'])
  })

  it('reports zones without geometry instead of guessing', () => {
    const broken: LayoutDashboard = {
      ...layout,
      components: { ...comps, t1: { ...comps.t1, geometry: { raw: null, fraction: null, pixels: null, pixels_snapped: null } } },
    }
    expect(unplaceable(broken, canvasFor(broken, { width: 0, height: 0 }))).toEqual(['t1'])
  })
})
