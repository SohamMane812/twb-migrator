/** Render a subtree inside a DashboardContext built from fixture responses. */
import { render } from '@testing-library/react'
import type { ReactNode } from 'react'
import { vi } from 'vitest'
import type { CardsResponse, ChartSpecsResponse, DashboardDetail } from '../api/schemas'
import { DashboardContext, type DashboardContextValue } from '../dashboard/DashboardContext'
import { buildDashboardModel } from '../dashboard/model'
import { cards, chartSpecs, detail } from './fixtures/controlled'

export function renderWithDashboard(
  ui: ReactNode,
  opts: { detail?: DashboardDetail; cards?: CardsResponse; specs?: ChartSpecsResponse; showOutlines?: boolean } = {},
) {
  const model = buildDashboardModel(opts.detail ?? detail, opts.cards ?? cards, opts.specs ?? chartSpecs)
  const ctx: DashboardContextValue = {
    model,
    selectedId: null,
    select: vi.fn(),
    cardStatus: {},
    reportCard: vi.fn(),
    showOutlines: opts.showOutlines ?? false,
  }
  return { ...render(<DashboardContext.Provider value={ctx}>{ui}</DashboardContext.Provider>), ctx, model }
}
