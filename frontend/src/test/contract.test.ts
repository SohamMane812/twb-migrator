/**
 * Contract tests against REAL backend responses recorded by
 * `python -m backend.export_frontend_fixtures` (see fixtures/generated/README.md).
 * Workbook-neutral: whatever dashboards the backend serves are checked the same way.
 * When nothing has been exported yet the suite is skipped, not passed silently.
 */
import { describe, expect, it } from 'vitest'
import {
  CardsResponseSchema,
  ChartSpecsResponseSchema,
  DashboardDetailSchema,
  DashboardListSchema,
  ErrorBodySchema,
  ExecuteResponseSchema,
} from '../api/schemas'
import { buildDashboardModel } from '../dashboard/model'
import { buildChartModel } from '../viz/chartModel'
import { rendererFor } from '../viz/renderers'

type Recorded = { status: number; body: unknown; card_id?: string; query_id?: string }
type Index = { dashboards: { dashboard_id: string; workbook_id: string; files: Record<string, string>; executes: string[] }[] }

const files = import.meta.glob('./fixtures/generated/*.json', { eager: true, import: 'default' }) as Record<string, unknown>
const byName: Record<string, unknown> = {}
for (const [path, json] of Object.entries(files)) byName[path.split('/').pop()!] = json
const index = byName['index.json'] as Index | undefined
const recorded = (name: string) => byName[name] as Recorded

describe.skipIf(!index)('contract: recorded backend responses', () => {
  it('dashboard list matches the schema', () => {
    expect(DashboardListSchema.safeParse(byName['dashboards.json']).success).toBe(true)
  })

  for (const d of index?.dashboards ?? []) {
    describe(`workbook ${d.workbook_id}`, () => {
      it('detail, cards and chart-specs match the schemas and link up', () => {
        const detail = DashboardDetailSchema.parse(recorded(d.files.detail).body)
        const cards = CardsResponseSchema.parse(recorded(d.files.cards).body)
        const specs = ChartSpecsResponseSchema.parse(recorded(d.files.chart_specs).body)
        const model = buildDashboardModel(detail, cards, specs)
        for (const c of cards.cards) {
          expect(detail.layout.components[c.component_id], `card ${c.card_id} has a layout zone`).toBeTruthy()
          if (c.worksheet_id) expect(model.specByWorksheet[c.worksheet_id], `card ${c.card_id} has a ChartSpec`).toBeTruthy()
        }
        for (const s of specs.specs) {
          if (s.kind !== 'unresolved') expect(rendererFor(s.kind), `renderer for ${s.kind}`).toBeTruthy()
        }
      })

      for (const name of d.executes) {
        it(`execute ${name}: success binds to its ChartSpec, failure uses the error envelope`, () => {
          const r = recorded(name)
          if (r.status !== 200) {
            expect(ErrorBodySchema.safeParse(r.body).success).toBe(true)
            return
          }
          const result = ExecuteResponseSchema.parse(r.body)
          const specs = ChartSpecsResponseSchema.parse(recorded(d.files.chart_specs).body)
          const spec = specs.specs.find((s) => s.worksheet_id === result.worksheet.id)
          expect(spec, 'ChartSpec for the executed worksheet').toBeTruthy()
          if (spec && spec.kind !== 'unresolved') expect(() => buildChartModel(spec, result)).not.toThrow()
        })
      }
    })
  }
})

describe.skipIf(Boolean(index))('contract fixtures not exported', () => {
  it('is skipped until `python -m backend.export_frontend_fixtures` has run', () => {
    expect(index).toBeUndefined()
  })
})
