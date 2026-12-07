import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

vi.mock('echarts', () => ({ init: vi.fn(() => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() })), registerMap: vi.fn() }))

import { App } from './App'
import { barResult, cards, chartSpecs, DASH_ID, dashboards, detail, missingDataBody, OTHER_DASH_ID, otherCards, otherChartSpecs, otherDetail } from './test/fixtures/controlled'
import { mockFetch } from './test/mockApi'

afterEach(() => {
  vi.unstubAllGlobals()
  window.location.hash = ''
})

function routes(exec: { status: number; body: unknown }) {
  return {
    'GET /api/dashboards': { status: 200, body: dashboards },
    [`GET /api/dashboards/${DASH_ID}`]: { status: 200, body: detail },
    [`GET /api/dashboards/${DASH_ID}/cards`]: { status: 200, body: cards },
    [`GET /api/dashboards/${DASH_ID}/chart-specs`]: { status: 200, body: chartSpecs },
    [`GET /api/dashboards/${OTHER_DASH_ID}`]: { status: 200, body: otherDetail },
    [`GET /api/dashboards/${OTHER_DASH_ID}/cards`]: { status: 200, body: otherCards },
    [`GET /api/dashboards/${OTHER_DASH_ID}/chart-specs`]: { status: 200, body: otherChartSpecs },
    'POST /api/queries/q_a/execute': exec,
  }
}

describe('App', () => {
  it('lists the dashboards the backend serves (none are built in)', async () => {
    mockFetch(routes({ status: 200, body: barResult }))
    render(<App />)
    await waitFor(() => expect(screen.getByText('2 dashboard(s) available. Choose one above.')).toBeTruthy())
    const options = screen.getAllByRole('option').map((o) => o.textContent)
    expect(options.some((t) => t?.includes('Test Dashboard') && t.includes('SYNTHETIC'))).toBe(true)
    expect(options.some((t) => t?.includes('Metadata Only') && t.includes('metadata only'))).toBe(true)
  })

  it('opens a dashboard, labels synthetic data and renders its cards', async () => {
    mockFetch(routes({ status: 200, body: barResult }))
    const { container } = render(<App />)
    await waitFor(() => screen.getByLabelText('Dashboard'))
    fireEvent.change(screen.getByLabelText('Dashboard'), { target: { value: DASH_ID } })
    await waitFor(() => expect(container.querySelector('.viz-card')?.getAttribute('data-state')).toBe('success'))
    expect(window.location.hash).toBe(`#/d/${DASH_ID}`)
    expect(container.querySelector('.banner')?.textContent?.toLowerCase()).toContain('synthetic')
  })

  it('shows missing-data cards for a metadata-only dashboard', async () => {
    mockFetch(routes({ status: 424, body: missingDataBody }))
    window.location.hash = `#/d/${OTHER_DASH_ID}`
    const { container } = render(<App />)
    await waitFor(() => expect(container.querySelector('.viz-card')?.getAttribute('data-state')).toBe('missing_data'))
  })

  it('explains an unreachable backend', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('Failed to fetch'))))
    render(<App />)
    await waitFor(() => expect(screen.getByRole('alert').textContent).toContain('network_error'))
  })
})
