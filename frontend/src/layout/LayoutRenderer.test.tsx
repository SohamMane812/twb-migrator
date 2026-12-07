import { fireEvent } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('echarts', () => ({ init: vi.fn(() => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() })), registerMap: vi.fn() }))

import { barResult, detail } from '../test/fixtures/controlled'
import { mockFetch } from '../test/mockApi'
import { renderWithDashboard } from '../test/renderWithDashboard'
import { canvasFor } from './geometry'
import { CANVAS_FALLBACK_BACKGROUND, LayoutRenderer } from './LayoutRenderer'

const canvas = canvasFor(detail.layout, { width: 0, height: 0 })

function zone(container: HTMLElement, id: string): HTMLElement {
  const el = container.querySelector<HTMLElement>(`[data-zone-id="${id}"]`)
  if (!el) throw new Error(`zone ${id} not rendered`)
  return el
}

beforeEach(() => {
  mockFetch({ 'POST /api/queries/q_a/execute': { status: 200, body: barResult } })
})
afterEach(() => vi.unstubAllGlobals())

describe('LayoutRenderer', () => {
  it('renders a canvas of the workbook size with the fallback background', () => {
    const { container } = renderWithDashboard(<LayoutRenderer layout={detail.layout} canvas={canvas} />)
    const c = container.querySelector<HTMLElement>('.canvas')!
    expect(c.style.width).toBe('400px')
    expect(c.style.height).toBe('300px')
    expect(c.dataset.canvasSource).toBe('workbook')
    expect(c.style.backgroundColor).toBe('rgb(255, 255, 255)')
    expect(CANVAS_FALLBACK_BACKGROUND).toBe('#ffffff')
  })

  it('renders every zone exactly once', () => {
    const { container } = renderWithDashboard(<LayoutRenderer layout={detail.layout} canvas={canvas} />)
    for (const id of detail.layout.component_order) {
      expect(container.querySelectorAll(`[data-zone-id="${id}"]`)).toHaveLength(1)
    }
  })

  it('keeps container nesting in the DOM and positions children relative to the parent', () => {
    const { container } = renderWithDashboard(<LayoutRenderer layout={detail.layout} canvas={canvas} />)
    const c1 = zone(container, 'c1')
    const f1 = zone(container, 'f1')
    expect(f1.parentElement).toBe(c1)
    expect(f1.style.left).toBe('0px')
    expect(f1.style.top).toBe('150px')
    expect(zone(container, 'v1').parentElement?.classList.contains('canvas')).toBe(true)
  })

  it('stacks zones by render order', () => {
    const { container } = renderWithDashboard(<LayoutRenderer layout={detail.layout} canvas={canvas} />)
    expect(Number(zone(container, 'x1').style.zIndex)).toBeGreaterThan(Number(zone(container, 'c1').style.zIndex))
  })

  it('applies margin as an inset and the zone background', () => {
    const { container } = renderWithDashboard(<LayoutRenderer layout={detail.layout} canvas={canvas} />)
    const deco = zone(container, 'v1').querySelector<HTMLElement>('.zone-decoration')!
    expect(deco.style.top).toBe('4px')
    expect(deco.style.left).toBe('4px')
    const spacer = zone(container, 's1').querySelector<HTMLElement>('.zone-decoration')!
    expect(spacer.style.backgroundColor).toBe('rgb(0, 170, 0)')
  })

  it('chooses components through the registry and shows unknown kinds as unsupported', () => {
    const { container } = renderWithDashboard(<LayoutRenderer layout={detail.layout} canvas={canvas} />)
    expect(zone(container, 'v1').dataset.renderer).toBe('VisualizationCard')
    expect(zone(container, 't1').dataset.renderer).toBe('TextZone')
    expect(zone(container, 'x1').dataset.renderer).toBe('UnsupportedZone')
  })

  it('renders text runs with their formatting', () => {
    const { container } = renderWithDashboard(<LayoutRenderer layout={detail.layout} canvas={canvas} />)
    const span = zone(container, 't1').querySelector<HTMLElement>('.text-zone span')!
    expect(span.textContent).toBe('Hello World')
    expect(span.style.fontWeight).toBe('700')
    expect(span.style.fontSize).toBe('14pt')
    expect(zone(container, 't1').querySelector<HTMLElement>('.text-zone')!.style.textAlign).toBe('center')
  })

  it('renders controls as disabled, labelled preview-only', () => {
    const { container } = renderWithDashboard(<LayoutRenderer layout={detail.layout} canvas={canvas} />)
    for (const id of ['p1', 'f1']) {
      const fs = zone(container, id).querySelector('fieldset')!
      expect(fs.disabled).toBe(true)
      expect(fs.querySelector('.chip-preview')?.getAttribute('title')).toMatch(/^Preview only/)
    }
    expect(zone(container, 'p1').textContent).toContain('Quantity')
  })

  it('selects a zone on click', () => {
    const { container, ctx } = renderWithDashboard(<LayoutRenderer layout={detail.layout} canvas={canvas} />)
    fireEvent.click(zone(container, 't1'))
    expect(ctx.select).toHaveBeenCalledWith('t1')
  })

  it('shows outline tags when outlines are on', () => {
    const { container } = renderWithDashboard(<LayoutRenderer layout={detail.layout} canvas={canvas} />, { showOutlines: true })
    expect(zone(container, 'v1').querySelector('.zone-tag')?.textContent).toContain('#v1')
  })
})
