/**
 * ChartSpec + query result -> ChartModel.
 *
 * The ChartModel is still library-independent: plain arrays of categories and values, resolved
 * titles and formats. Columns are matched by name; a spec column missing from the result is an
 * error (ChartBindingError), never a silent blank chart.
 */
import type { AxisTitle, ChartSpec, ColorSpec, ExecuteResponse, NumberFormat, ResultColumn } from '../api/schemas'
import { formatValue, toNumber } from './format'
import { resolveSegments } from './text'

export class ChartBindingError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'ChartBindingError'
  }
}

export interface SeriesModel {
  column: string
  caption: string
  role: 'value' | 'color' | 'tooltip'
  values: (number | null)[]
  color: ColorSpec
  labels: boolean
  format: NumberFormat | null
  axisTitle: string | null
  min: number | null
  max: number | null
}

export interface KpiModel {
  column: string
  caption: string
  value: number | null
  text: string
}

export interface ChartModel {
  kind: ChartSpec['kind']
  orientation: 'horizontal' | 'vertical' | null
  layout: ChartSpec['layout']
  rowCount: number
  category: { column: string; caption: string; temporal: boolean; values: (string | number | null)[]; axisTitle: string | null } | null
  series: SeriesModel[]
  kpis: KpiModel[]
  table: { columns: { name: string; caption: string }[]; rows: string[][] } | null
  tooltips: string[] | null
  appearance: ChartSpec['appearance']
}

function indexColumns(columns: ResultColumn[]): Map<string, number> {
  const m = new Map<string, number>()
  columns.forEach((c, i) => m.set(c.name, i))
  return m
}

function need(idx: Map<string, number>, column: string, spec: ChartSpec): number {
  const i = idx.get(column)
  if (i === undefined) {
    throw new ChartBindingError(`ChartSpec for '${spec.worksheet_name}' needs column '${column}', which the query result does not contain`)
  }
  return i
}

function axisTitle(t: AxisTitle | null | undefined, params: Record<string, unknown>): string | null {
  if (!t || !t.visible) return null
  return resolveSegments(t.segments, params) || null
}

export function buildChartModel(spec: ChartSpec, result: ExecuteResponse, params: Record<string, unknown> = {}): ChartModel {
  const idx = indexColumns(result.columns)
  const rows = result.rows
  const series: SeriesModel[] = spec.measures.map((m) => {
    const i = need(idx, m.column, spec)
    const values = rows.map((r) => toNumber(r[i]))
    const finite = values.filter((v): v is number => v !== null)
    return {
      column: m.column,
      caption: m.caption,
      role: m.role,
      values,
      color: m.color,
      labels: m.labels,
      format: m.format ?? null,
      axisTitle: axisTitle(m.axis_title, params),
      min: finite.length ? Math.min(...finite) : null,
      max: finite.length ? Math.max(...finite) : null,
    }
  })

  let category: ChartModel['category'] = null
  if (spec.category) {
    const i = need(idx, spec.category.column, spec)
    category = {
      column: spec.category.column,
      caption: spec.category.caption,
      temporal: spec.category.temporal,
      values: rows.map((r) => {
        const v = r[i]
        return typeof v === 'string' || typeof v === 'number' ? v : v === null || v === undefined ? null : String(v)
      }),
      axisTitle: axisTitle(spec.category.axis_title, params),
    }
  }

  const kpis: KpiModel[] =
    spec.kind === 'kpi'
      ? spec.measures.map((m, k) => {
          const v = rows.length ? series[k].values[0] : null
          return { column: m.column, caption: m.caption, value: v, text: formatValue(v, 'number', m.format) }
        })
      : []

  let table: ChartModel['table'] = null
  if (spec.kind === 'table') {
    const cols = (spec.table_columns.length ? spec.table_columns : result.columns.filter((c) => !c.hidden).map((c) => c.name)).map(
      (name) => {
        const i = need(idx, name, spec)
        return { name, caption: result.columns[i].caption, i, json: result.columns[i].json_type }
      },
    )
    table = {
      columns: cols.map((c) => ({ name: c.name, caption: c.caption })),
      rows: rows.map((r) => cols.map((c) => formatValue(r[c.i], c.json))),
    }
  }

  let tooltips: string[] | null = null
  if (spec.tooltip && spec.tooltip.length) {
    const fmtBy = new Map(spec.measures.map((m) => [m.column, m.format ?? null]))
    tooltips = rows.map((r) =>
      resolveSegments(spec.tooltip, params, (col) => {
        const i = idx.get(col)
        if (i === undefined) return undefined
        return formatValue(r[i], result.columns[i].json_type, fmtBy.get(col))
      }),
    )
  }

  return {
    kind: spec.kind,
    orientation: spec.orientation ?? null,
    layout: spec.layout,
    rowCount: result.row_count,
    category,
    series,
    kpis,
    table,
    tooltips,
    appearance: spec.appearance,
  }
}
