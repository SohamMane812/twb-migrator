/**
 * CONTROLLED TEST FIXTURES - hand-written, synthetic, not from any real workbook.
 *
 * A tiny 400 x 300 dashboard with a vertical container (parameter + filter control), one bar
 * chart card, a text zone, a spacer and an unknown zone kind. Every object is parsed with the
 * app's zod schemas, so a fixture that drifts from the API contract fails loudly.
 * Real backend responses are checked separately by contract.test.ts (generated fixtures).
 */
import {
  CardsResponseSchema,
  ChartSpecSchema,
  ChartSpecsResponseSchema,
  DashboardDetailSchema,
  DashboardListSchema,
  ExecuteResponseSchema,
  type ChartSpec,
} from '../../api/schemas'

export const DASH_ID = 'test-dash-1'
export const OTHER_DASH_ID = 'test-dash-2'
const SRC = { xpath: '/workbook/dashboards/dashboard/zones/zone[1]', line: 1 }
const NO_SIDES = { top: null, right: null, bottom: null, left: null }

function comp(id: string, type: string, kind: string, px: [number, number, number, number], extra: Record<string, unknown> = {}) {
  const [x, y, w, h] = px
  return {
    component_id: id,
    component_type: type,
    tableau_kind: kind,
    label: null,
    parent_id: null,
    children: [],
    depth: 0,
    render_order: 0,
    positioning: { mode: 'floating', evidence_level: 'inferred', basis: 'test' },
    geometry: {
      raw: { x: (x / 400) * 100000, y: (y / 300) * 100000, w: (w / 400) * 100000, h: (h / 300) * 100000 },
      fraction: { x: x / 400, y: y / 300, w: w / 400, h: h / 300 },
      pixels: { x, y, w, h },
      pixels_snapped: { x, y, w, h },
    },
    container: null,
    box: { margin: NO_SIDES, padding: NO_SIDES, border: { width: NO_SIDES, style: {}, color: {} }, background_color: null, raw_formats: {} },
    content: { worksheet: null, show_title: null, text: null, control_field: null, control_mode: null, filter_id: null, parameter_id: null },
    raw_attributes: {},
    source: SRC,
    ...extra,
  }
}

const components = {
  c1: comp('c1', 'container', 'layout-flow', [0, 0, 100, 300], {
    children: ['p1', 'f1'],
    render_order: 0,
    container: { tableau_type: 'layout-flow', orientation: 'vertical', child_ids: ['p1', 'f1'] },
  }),
  p1: comp('p1', 'parameter_control', 'paramctrl', [0, 0, 100, 150], {
    parent_id: 'c1',
    depth: 1,
    render_order: 1,
    label: 'Metric',
    positioning: { mode: 'tiled', evidence_level: 'structural', basis: 'nested' },
    content: { parameter_id: '[Parameters].[P1]', control_mode: 'list' },
  }),
  f1: comp('f1', 'filter_control', 'filter', [0, 150, 100, 150], {
    parent_id: 'c1',
    depth: 1,
    render_order: 2,
    label: 'Region',
    positioning: { mode: 'tiled', evidence_level: 'structural', basis: 'nested' },
    content: { filter_id: 'F1', control_mode: 'dropdown' },
  }),
  v1: comp('v1', 'visualization', 'worksheet', [100, 0, 300, 200], {
    render_order: 3,
    content: { worksheet: 'SheetA', show_title: null },
    box: {
      margin: { top: 4, right: 4, bottom: 4, left: 4 },
      padding: NO_SIDES,
      border: { width: { top: 1, right: 1, bottom: 1, left: 1 }, style: { top: 'solid', right: 'solid', bottom: 'solid', left: 'solid' }, color: {} },
      background_color: null,
    },
  }),
  t1: comp('t1', 'text', 'text', [100, 200, 300, 60], {
    render_order: 4,
    content: {
      text: { text: 'Hello World', runs: [{ text: 'Hello World', attributes: { bold: 'true', fontsize: '14', fontcolor: '#aa0000', fontalignment: '1' } }] },
    },
  }),
  s1: comp('s1', 'spacer', 'empty', [100, 260, 300, 40], {
    render_order: 5,
    box: { margin: NO_SIDES, padding: NO_SIDES, border: null, background_color: '#00aa00' },
  }),
  x1: comp('x1', 'unknown', 'mystery-widget', [0, 0, 20, 20], { render_order: 6 }),
}

export const dashboards = DashboardListSchema.parse({
  dashboards: [
    { dashboard_id: DASH_ID, name: 'Test Dashboard', workbook_id: 'wb_test', workbook_file: 'test.twb', source_sha256: 'abc', data_label: 'synthetic-fixture', cards: 1, query_status: { blocked_missing_data: 1 }, cards_execution_ready: 1 },
    { dashboard_id: OTHER_DASH_ID, name: 'Metadata Only', workbook_id: 'wb_meta', workbook_file: 'meta.twb', source_sha256: 'def', data_label: 'user-supplied', cards: 1, query_status: { blocked_missing_data: 1 }, cards_execution_ready: 0 },
  ],
})

function detailFor(id: string, name: string, label: string) {
  return DashboardDetailSchema.parse({
    dashboard_id: id,
    name,
    workbook_id: 'wb_test',
    data_label: label,
    size: { sizing_mode: 'fixed', width_px: 400, height_px: 300 },
    layout: {
      name,
      sizing: { mode: 'fixed', reference_canvas: { width: 400, height: 300 }, reference_source: 'fixed-size' },
      coordinate_system: { units: 'normalized' },
      root_ids: ['c1', 'v1', 't1', 's1', 'x1'],
      component_order: ['c1', 'p1', 'f1', 'v1', 't1', 's1', 'x1'],
      components,
      source: SRC,
    },
    cards: [{ card_id: `${id}/v1`, component_id: 'v1', worksheet: 'SheetA', worksheet_id: 'ws-a', query_id: 'q_a', layout_ref: 'x', worksheet_ref: 'y' }],
    parameters: [],
  })
}

export const detail = detailFor(DASH_ID, 'Test Dashboard', 'synthetic-fixture')
export const otherDetail = detailFor(OTHER_DASH_ID, 'Metadata Only', 'user-supplied')

function cardsFor(id: string) {
  return CardsResponseSchema.parse({
    dashboard_id: id,
    workbook_id: 'wb_test',
    cards: [
      { card_id: `${id}/v1`, component_id: 'v1', component_type: 'visualization', label: 'SheetA', worksheet: 'SheetA', worksheet_id: 'ws-a', query_id: 'q_a', pixels_snapped: { x: 100, y: 0, w: 300, h: 200 }, layout_ref: 'x', metadata_status: 'blocked_missing_data', highest_level: 'sql_schema_bound', execution_ready: true, blocked_by: [] },
    ],
    controls: [
      {
        component_id: 'p1',
        component_type: 'parameter_control',
        label: 'Metric',
        filter_id: null,
        parameter_id: '[Parameters].[P1]',
        runtime_parameters: [{ name: 'p_metric', kind: 'tableau_parameter', sql_type: 'VARCHAR', default: 'Sales', allowed_values: ['Sales', 'Quantity'], nullable: false, owner: '[Parameters].[P1]', description: '' }],
        affects_card_ids: [`${id}/v1`],
        affects_query_ids: ['q_a'],
      },
      {
        component_id: 'f1',
        component_type: 'filter_control',
        label: 'Region',
        filter_id: 'F1',
        parameter_id: null,
        runtime_parameters: [
          { name: 'f_region_all', kind: 'filter_all', sql_type: 'BOOLEAN', default: true, allowed_values: null, nullable: false, owner: 'F1', description: '' },
          { name: 'f_region_values', kind: 'filter_values', sql_type: 'VARCHAR[]', default: [], allowed_values: null, nullable: false, owner: 'F1', description: '' },
        ],
        affects_card_ids: [`${id}/v1`],
        affects_query_ids: ['q_a'],
      },
    ],
    actions: [],
  })
}

export const cards = cardsFor(DASH_ID)
export const otherCards = cardsFor(OTHER_DASH_ID)

const baseSpec = {
  spec_version: '0.5.0',
  worksheet_id: 'ws-a',
  worksheet_name: 'SheetA',
  query_id: 'q_a',
  marks: [{ pane_id: null, tableau_mark_class: 'Automatic', axis_column: null }],
  table_columns: [],
  geo: null,
  tooltip: null,
  appearance: { gridlines: false, axis_line: null, zero_line: null },
  fallbacks: ['test fallback'],
  diagnostics: [],
  source_refs: {},
}
const salesMeasure = {
  column: 'sum_sales',
  caption: 'SUM(Sales)',
  field_instance: '[d].[sum:sales:qk]',
  aggregation: 'SUM',
  role: 'value',
  format: { raw: 'n#,##0.0', decimals: 1, thousands: true, percent: false, prefix: '', suffix: '', source: 's' },
  color: { mode: 'sequential', colors: ['#ffffff', '#000000'], column: 'sum_sales', source: 's' },
  labels: true,
  axis_title: { visible: false, segments: [], source: 's' },
}

export const barSpec: ChartSpec = ChartSpecSchema.parse({
  ...baseSpec,
  kind: 'bar',
  layout: 'single',
  orientation: 'horizontal',
  inference: { resolution: 'inferred', confidence: 'high', rule: 'automatic_dimension_vs_measure', evidence: ['one dimension vs a measure'], caveats: [] },
  title: { segments: [{ text: 'Sales by ' }, { parameter_id: '[Parameters].[P1]', runtime_parameter: 'p_metric', default: 'Sales' }], style: { bold: true, align: 'center' }, dynamic: true, source: 't' },
  category: { column: 'region', caption: 'Region', field_instance: '[d].[none:region:nk]', temporal: false, continuous: false, axis_title: { visible: true, segments: [{ text: 'Region' }], source: 'd' } },
  measures: [salesMeasure],
})

export const lineSpec: ChartSpec = ChartSpecSchema.parse({
  ...baseSpec,
  kind: 'line',
  layout: 'single',
  orientation: 'vertical',
  inference: { resolution: 'inferred', confidence: 'high', rule: 'automatic_continuous_date', evidence: ['continuous date'], caveats: [] },
  title: null,
  category: { column: 'tmn_date', caption: 'MONTH(Date)', field_instance: '[d].[tmn:date:qk]', temporal: true, continuous: true, axis_title: { visible: false, segments: [], source: 's' } },
  measures: [{ ...salesMeasure, color: { mode: 'fixed', colors: ['#013220'], column: null, source: 'pane style' }, labels: false }],
})

export const kpiSpec: ChartSpec = ChartSpecSchema.parse({
  ...baseSpec,
  kind: 'kpi',
  layout: 'kpi_row',
  orientation: null,
  inference: { resolution: 'inferred', confidence: 'high', rule: 'automatic_measure_values_text', evidence: ['measure values'], caveats: [] },
  title: null,
  category: null,
  measures: [salesMeasure, { ...salesMeasure, column: 'cnt', caption: 'CNT(orders)', format: null, color: { mode: 'default', colors: [], column: null, source: 'none' } }],
  appearance: { background_color: '#013220', text_color: '#ffffff', value_font_size_pt: 20, value_bold: true },
})

export const facetSpec: ChartSpec = ChartSpecSchema.parse({
  ...barSpec,
  layout: 'facet_columns',
  measures: [salesMeasure, { ...salesMeasure, column: 'cnt', caption: 'CNT(orders)', color: { mode: 'sequential', colors: ['#eeeeee', '#ff0000'], column: 'cnt', source: 's' } }],
})

export const mapSpec: ChartSpec = ChartSpecSchema.parse({
  ...baseSpec,
  kind: 'filled_map',
  layout: 'single',
  orientation: null,
  inference: { resolution: 'inferred', confidence: 'medium', rule: 'automatic_generated_geometry', evidence: ['generated geometry'], caveats: ['could be symbol map'] },
  title: null,
  category: { column: 'place', caption: 'Place', field_instance: '[d].[none:place:nk]', temporal: false, continuous: false, semantic_role: '[Country].[Name]' },
  geo: { column: 'place', semantic_role: '[Country].[Name]', geometry: 'generated', matching: 'exact' },
  measures: [{ ...salesMeasure, role: 'color' }, { ...salesMeasure, column: 'cnt', caption: 'CNT', role: 'tooltip', format: null }],
  tooltip: [{ column: 'place' }, { text: '\nSales: ' }, { column: 'sum_sales' }],
})

export const unresolvedSpec: ChartSpec = ChartSpecSchema.parse({
  ...baseSpec,
  kind: 'unresolved',
  layout: 'none',
  orientation: null,
  inference: { resolution: 'unresolved', confidence: 'none', rule: 'query_unsupported', evidence: ['Phase 3: table calculation RANK()'], caveats: ['Nothing is drawn.'] },
  title: null,
  category: null,
  measures: [],
})

export const chartSpecs = ChartSpecsResponseSchema.parse({
  dashboard_id: DASH_ID,
  workbook_id: 'wb_test',
  spec_version: '0.5.0',
  card_worksheets: { [`${DASH_ID}/v1`]: 'ws-a' },
  specs: [barSpec],
})
export const otherChartSpecs = ChartSpecsResponseSchema.parse({ ...chartSpecs, dashboard_id: OTHER_DASH_ID, card_worksheets: { [`${OTHER_DASH_ID}/v1`]: 'ws-a' } })

const provenance = {
  label: 'synthetic-fixture',
  synthetic: true,
  statement: 'SYNTHETIC test data',
  sources: [],
  tableau_snapshot: { extract_update_time: null, results_validated_against_snapshot: false, note: 'not compared' },
}

export function result(columns: [string, string, 'dimension' | 'measure'][], rows: unknown[][]) {
  return ExecuteResponseSchema.parse({
    query_id: 'q_a',
    card_id: `${DASH_ID}/v1`,
    workbook_id: 'wb_test',
    worksheet: { id: 'ws-a', name: 'SheetA' },
    status: 'ok',
    columns: columns.map(([name, json_type, role]) => ({ name, sql_type: json_type === 'number' ? 'DOUBLE' : 'VARCHAR', json_type, role, caption: name, field_instance: name, hidden: false })),
    rows,
    row_count: rows.length,
    offset: 0,
    limit: 1000,
    has_more: false,
    next_offset: null,
    parameters: { effective: {}, supplied: [], defaulted: [] },
    data_provenance: provenance,
    diagnostics: [],
  })
}

export const barResult = result(
  [
    ['region', 'string', 'dimension'],
    ['sum_sales', 'number', 'measure'],
  ],
  [
    ['East', 130],
    ['North', 70],
    ['West', 70],
    ['Atlantis', 10],
  ],
)

export const missingDataBody = {
  error: {
    code: 'missing_data_source',
    message: "execution is blocked: required data for 'SheetA' is not available",
    details: { required_sources: [{ table: 'orders.csv', state: 'missing', expected_file_name: 'orders.csv' }] },
  },
}
