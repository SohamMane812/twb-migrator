/**
 * The loaded dashboard: Phase 2 layout + Phase 4 cards/controls + Phase 5 ChartSpecs, indexed for
 * lookup. The links themselves (card -> worksheet -> query) come from the backend; nothing here
 * re-derives a mapping.
 */
import type {
  CardEntry,
  CardsResponse,
  ChartSpec,
  ChartSpecsResponse,
  ControlEntry,
  DashboardDetail,
  LayoutComponent,
  RuntimeParameter,
} from '../api/schemas'

export interface DashboardModel {
  id: string
  name: string
  workbookId: string
  dataLabel: string
  detail: DashboardDetail
  cards: CardsResponse
  specs: ChartSpecsResponse
  cardByComponent: Record<string, CardEntry>
  controlByComponent: Record<string, ControlEntry>
  specByWorksheet: Record<string, ChartSpec>
  parameterByName: Record<string, RuntimeParameter>
}

export function buildDashboardModel(detail: DashboardDetail, cards: CardsResponse, specs: ChartSpecsResponse): DashboardModel {
  const cardByComponent: Record<string, CardEntry> = {}
  for (const c of cards.cards) cardByComponent[c.component_id] = c
  const controlByComponent: Record<string, ControlEntry> = {}
  for (const c of cards.controls) controlByComponent[c.component_id] = c
  const specByWorksheet: Record<string, ChartSpec> = {}
  for (const s of specs.specs) specByWorksheet[s.worksheet_id] = s
  const parameterByName: Record<string, RuntimeParameter> = {}
  for (const p of detail.parameters) parameterByName[p.name] = p
  for (const c of cards.controls) for (const p of c.runtime_parameters) parameterByName[p.name] = p
  return {
    id: detail.dashboard_id,
    name: detail.name,
    workbookId: detail.workbook_id,
    dataLabel: detail.data_label,
    detail,
    cards,
    specs,
    cardByComponent,
    controlByComponent,
    specByWorksheet,
    parameterByName,
  }
}

export function specForComponent(m: DashboardModel, c: LayoutComponent): { card?: CardEntry; spec?: ChartSpec } {
  const card = m.cardByComponent[c.component_id]
  const spec = card?.worksheet_id ? m.specByWorksheet[card.worksheet_id] : undefined
  return { card, spec }
}

/** Current value of every runtime parameter. Phase 5 uses the defaults only (controls are preview-only). */
export function defaultParameterValues(m: DashboardModel): Record<string, unknown> {
  const out: Record<string, unknown> = {}
  for (const [name, p] of Object.entries(m.parameterByName)) out[name] = p.default
  return out
}
