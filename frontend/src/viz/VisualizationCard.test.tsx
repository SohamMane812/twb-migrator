import { screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

vi.mock('echarts', () => ({ init: vi.fn(() => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() })), registerMap: vi.fn() }))

import { ChartSpecsResponseSchema } from '../api/schemas'
import { barResult, chartSpecs, DASH_ID, detail, kpiSpec, missingDataBody, result, unresolvedSpec } from '../test/fixtures/controlled'
import { mockFetch } from '../test/mockApi'
import { renderWithDashboard } from '../test/renderWithDashboard'
import { VisualizationCard } from './VisualizationCard'

const v1 = detail.layout.components.v1
const EXEC = 'POST /api/queries/q_a/execute'
const withSpec = (spec: typeof kpiSpec) => ChartSpecsResponseSchema.parse({ ...chartSpecs, specs: [spec] })

afterEach(() => vi.unstubAllGlobals())

function card(container: HTMLElement): HTMLElement {
  return container.querySelector<HTMLElement>('.viz-card')!
}

describe('VisualizationCard', () => {
  it('goes from loading to a rendered chart, with title from the spec at the parameter default', async () => {
    mockFetch({ [EXEC]: { status: 200, body: barResult } })
    const { container, ctx } = renderWithDashboard(<VisualizationCard component={v1} />)
    expect(screen.getByRole('status')).toBeTruthy()
    await waitFor(() => expect(card(container).dataset.state).toBe('success'))
    expect(screen.getByTestId('echart')).toBeTruthy()
    expect(container.querySelector('.viz-title')?.textContent).toBe('Sales by Sales')
    expect(screen.getByTestId('inference-chip').textContent).toBe('inferred bar · high')
    expect(container.textContent).toContain('synthetic data')
    await waitFor(() =>
      expect(ctx.reportCard).toHaveBeenLastCalledWith(`${DASH_ID}/v1`, expect.objectContaining({ state: 'success', httpStatus: 200, rowCount: 4, renderer: 'EChartsRenderer' })),
    )
  })

  it('shows the missing-data state for a 424 and lists the required sources', async () => {
    mockFetch({ [EXEC]: { status: 424, body: missingDataBody } })
    const { container } = renderWithDashboard(<VisualizationCard component={v1} />)
    await waitFor(() => expect(card(container).dataset.state).toBe('missing_data'))
    expect(container.textContent).toContain('Data not available')
    expect(container.textContent).toContain('orders.csv')
    expect(container.querySelector('[data-testid="echart"]')).toBeNull()
  })

  it('shows the unsupported state for an unsupported query', async () => {
    mockFetch({ [EXEC]: { status: 422, body: { error: { code: 'unsupported_query', message: 'x', details: { reasons: ['table calculation RANK()'] } } } } })
    const { container } = renderWithDashboard(<VisualizationCard component={v1} />)
    await waitFor(() => expect(card(container).dataset.state).toBe('unsupported'))
    expect(container.textContent).toContain('table calculation RANK()')
  })

  it('shows an error for other failures', async () => {
    mockFetch({ [EXEC]: { status: 500, body: { error: { code: 'internal_error', message: 'boom', details: {} } } } })
    const { container } = renderWithDashboard(<VisualizationCard component={v1} />)
    await waitFor(() => expect(card(container).dataset.state).toBe('error'))
    expect(screen.getByRole('alert').textContent).toContain('internal_error')
  })

  it('shows the empty state for zero rows', async () => {
    mockFetch({ [EXEC]: { status: 200, body: result([['region', 'string', 'dimension'], ['sum_sales', 'number', 'measure']], []) } })
    const { container } = renderWithDashboard(<VisualizationCard component={v1} />)
    await waitFor(() => expect(card(container).dataset.state).toBe('empty'))
  })

  it('reports a binding error instead of drawing a blank chart', async () => {
    mockFetch({ [EXEC]: { status: 200, body: result([['region', 'string', 'dimension']], [['East']]) } })
    const { container } = renderWithDashboard(<VisualizationCard component={v1} />)
    await waitFor(() => expect(container.textContent).toContain("needs column 'sum_sales'"))
    expect(container.querySelector('[data-testid="echart"]')).toBeNull()
  })

  it('does not execute an unresolved spec and explains why', async () => {
    const { fn } = mockFetch({})
    const { container } = renderWithDashboard(<VisualizationCard component={v1} />, { specs: withSpec(unresolvedSpec) })
    expect(card(container).dataset.state).toBe('unresolved')
    expect(container.textContent).toContain('query_unsupported')
    expect(fn).not.toHaveBeenCalled()
  })

  it('renders KPI values with the spec appearance', async () => {
    mockFetch({ [EXEC]: { status: 200, body: result([['sum_sales', 'number', 'measure'], ['cnt', 'number', 'measure']], [[1234.56, 7]]) } })
    const { container } = renderWithDashboard(<VisualizationCard component={v1} />, { specs: withSpec(kpiSpec) })
    await waitFor(() => expect(container.querySelectorAll('.kpi')).toHaveLength(2))
    const value = container.querySelector<HTMLElement>('.kpi-value')!
    expect(value.textContent).toBe('1,234.6')
    expect(value.style.fontSize).toBe('20pt')
    expect(container.querySelector<HTMLElement>('.kpi-row')!.style.backgroundColor).toBe('rgb(1, 50, 32)')
  })
})
