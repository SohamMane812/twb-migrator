/**
 * Runtime-validated API contract (mirrors backend/schemas.py, extractor/layout_schema.py,
 * vizspec/schema.py). Every response is parsed with these schemas; anything that does not
 * match becomes an `unexpected_response` ApiError instead of a broken render.
 *
 * Fields the renderer does not need are allowed through loosely; fields it does need are typed.
 */
import { z } from 'zod'

const nstr = z.string().nullish()
const nnum = z.number().nullish()
const nbool = z.boolean().nullish()

export const RectSchema = z.object({ x: z.number(), y: z.number(), w: z.number(), h: z.number() })
export const SourceRefSchema = z.object({ xpath: z.string(), line: nnum })

// ------------------------------------------------------------------ discovery
export const DashboardSummarySchema = z.object({
  dashboard_id: z.string(),
  name: z.string(),
  workbook_id: z.string(),
  workbook_file: z.string(),
  source_sha256: z.string(),
  data_label: z.string(),
  cards: z.number(),
  query_status: z.record(z.string(), z.number()),
  cards_execution_ready: z.number(),
})
export const DashboardListSchema = z.object({ dashboards: z.array(DashboardSummarySchema) })

// ------------------------------------------------------------------ Phase 2 layout
const SidesSchema = z.object({ top: nnum, right: nnum, bottom: nnum, left: nnum })
const BorderSchema = z.object({
  width: SidesSchema.nullish(),
  style: z.record(z.string(), nstr).nullish(),
  color: z.record(z.string(), nstr).nullish(),
})
export const BoxSchema = z.object({
  margin: SidesSchema.nullish(),
  padding: SidesSchema.nullish(),
  border: BorderSchema.nullish(),
  background_color: nstr,
  background_transparency: nstr,
  halign: nstr,
  valign: nstr,
  raw_formats: z.record(z.string(), z.string()).nullish(),
})
export const FormattedRunSchema = z.object({ text: z.string(), attributes: z.record(z.string(), z.string()).default({}) })
export const FieldRefSchema = z.object({ raw: z.string(), instance: z.string(), field: z.string(), datasource: nstr })
export const ContentSchema = z.object({
  worksheet: nstr,
  show_title: nbool,
  text: z.object({ text: z.string(), runs: z.array(FormattedRunSchema) }).nullish(),
  control_field: FieldRefSchema.nullish(),
  control_mode: nstr,
  filter_id: nstr,
  filter_scope: nstr,
  card_origin_sheet: nstr,
  parameter_id: nstr,
  legend_kind: nstr,
  url: nstr,
  image: z.record(z.string(), z.string()).nullish(),
})
export const LayoutComponentSchema = z.object({
  component_id: z.string(),
  component_type: z.string(),
  tableau_kind: z.string(),
  label: nstr,
  parent_id: nstr,
  children: z.array(z.string()),
  depth: z.number(),
  render_order: z.number(),
  positioning: z.object({ mode: z.string(), evidence_level: z.string(), basis: z.string() }),
  geometry: z.object({
    raw: RectSchema.nullish(),
    fraction: RectSchema.nullish(),
    pixels: RectSchema.nullish(),
    pixels_snapped: RectSchema.nullish(),
  }),
  container: z.object({ tableau_type: z.string(), orientation: nstr, child_ids: z.array(z.string()) }).nullish(),
  box: BoxSchema.nullish(),
  content: ContentSchema.nullish(),
  raw_attributes: z.record(z.string(), z.string()).nullish(),
  source: SourceRefSchema,
})
export const LayoutDashboardSchema = z.object({
  name: z.string(),
  sizing: z.object({
    mode: nstr,
    reference_canvas: z.object({ width: z.number(), height: z.number() }).nullish(),
    reference_source: nstr,
  }),
  coordinate_system: z.object({ units: z.string() }),
  root_ids: z.array(z.string()),
  component_order: z.array(z.string()),
  components: z.record(z.string(), LayoutComponentSchema),
  source: SourceRefSchema,
})

// ------------------------------------------------------------------ Phase 4 dashboard / cards
export const RuntimeParameterSchema = z.object({
  name: z.string(),
  kind: z.string(),
  sql_type: z.string(),
  default: z.unknown().optional(),
  allowed_values: z.array(z.unknown()).nullish(),
  nullable: z.boolean(),
  owner: z.string(),
  description: z.string().default(''),
})
export const CardMappingSchema = z.object({
  card_id: z.string(),
  component_id: z.string(),
  worksheet: z.string(),
  worksheet_id: z.string(),
  query_id: nstr,
  layout_ref: z.string(),
  worksheet_ref: z.string(),
})
export const DashboardDetailSchema = z.object({
  dashboard_id: z.string(),
  name: z.string(),
  workbook_id: z.string(),
  data_label: z.string(),
  size: z.object({ sizing_mode: nstr, width_px: nnum, height_px: nnum }),
  layout: LayoutDashboardSchema,
  cards: z.array(CardMappingSchema),
  parameters: z.array(RuntimeParameterSchema),
})
export const CardEntrySchema = z.object({
  card_id: z.string(),
  component_id: z.string(),
  component_type: z.string(),
  label: nstr,
  worksheet: nstr,
  worksheet_id: nstr,
  query_id: nstr,
  pixels_snapped: RectSchema.nullish(),
  layout_ref: z.string(),
  metadata_status: nstr,
  highest_level: nstr,
  execution_ready: z.boolean(),
  blocked_by: z.array(z.string()),
})
export const ControlEntrySchema = z.object({
  component_id: z.string(),
  component_type: z.string(),
  label: nstr,
  filter_id: nstr,
  parameter_id: nstr,
  runtime_parameters: z.array(RuntimeParameterSchema),
  affects_card_ids: z.array(z.string()),
  affects_query_ids: z.array(z.string()),
})
export const ActionEntrySchema = z.object({
  action: z.string(),
  caption: nstr,
  source_card_ids: z.array(z.string()),
  runtime_parameters: z.array(RuntimeParameterSchema),
  target_card_ids: z.array(z.string()),
  target_query_ids: z.array(z.string()),
  auto_clear: nbool,
})
export const CardsResponseSchema = z.object({
  dashboard_id: z.string(),
  workbook_id: z.string(),
  cards: z.array(CardEntrySchema),
  controls: z.array(ControlEntrySchema),
  actions: z.array(ActionEntrySchema),
})

// ------------------------------------------------------------------ Phase 5 ChartSpec
export const TextSegmentSchema = z.object({
  text: nstr,
  column: nstr,
  field_instance: nstr,
  parameter_id: nstr,
  runtime_parameter: nstr,
  default: z.unknown().optional(),
})
export const TextStyleSchema = z.object({
  bold: nbool,
  italic: nbool,
  align: z.enum(['left', 'center', 'right']).nullish(),
  font_size_pt: nnum,
  color: nstr,
  font_family: nstr,
})
export const TitleSpecSchema = z.object({
  segments: z.array(TextSegmentSchema),
  style: TextStyleSchema.nullish(),
  dynamic: z.boolean(),
  source: z.string(),
})
export const AxisTitleSchema = z.object({ visible: z.boolean(), segments: z.array(TextSegmentSchema), source: z.string() })
export const NumberFormatSchema = z.object({
  raw: nstr,
  decimals: nnum,
  thousands: z.boolean(),
  percent: z.boolean(),
  prefix: z.string(),
  suffix: z.string(),
  source: z.string(),
})
export const ColorSpecSchema = z.object({
  mode: z.enum(['fixed', 'sequential', 'default']),
  colors: z.array(z.string()),
  column: nstr,
  source: z.string(),
})
export const FieldBindingSchema = z.object({
  column: z.string(),
  caption: z.string(),
  field_instance: z.string(),
  temporal: z.boolean(),
  continuous: z.boolean(),
  semantic_role: nstr,
  axis_title: AxisTitleSchema.nullish(),
})
export const MeasureBindingSchema = z.object({
  column: z.string(),
  caption: z.string(),
  field_instance: z.string(),
  aggregation: z.string(),
  role: z.enum(['value', 'color', 'tooltip']),
  format: NumberFormatSchema.nullish(),
  color: ColorSpecSchema,
  labels: z.boolean(),
  axis_title: AxisTitleSchema.nullish(),
})
export const ChartKindSchema = z.enum(['kpi', 'bar', 'line', 'table', 'filled_map', 'symbol_map', 'scatter', 'unresolved'])
export const ChartSpecSchema = z.object({
  spec_version: z.string(),
  worksheet_id: z.string(),
  worksheet_name: z.string(),
  query_id: nstr,
  kind: ChartKindSchema,
  layout: z.enum(['single', 'facet_columns', 'facet_rows', 'kpi_row', 'none']),
  orientation: z.enum(['horizontal', 'vertical']).nullish(),
  inference: z.object({
    resolution: z.enum(['explicit', 'inferred', 'unresolved']),
    confidence: z.enum(['explicit', 'high', 'medium', 'low', 'none']),
    rule: z.string(),
    evidence: z.array(z.string()),
    caveats: z.array(z.string()),
  }),
  marks: z.array(z.object({ pane_id: nstr, tableau_mark_class: nstr, axis_column: nstr })),
  title: TitleSpecSchema.nullish(),
  category: FieldBindingSchema.nullish(),
  measures: z.array(MeasureBindingSchema),
  table_columns: z.array(z.string()),
  geo: z.object({ column: z.string(), semantic_role: nstr, geometry: z.string(), matching: z.string() }).nullish(),
  tooltip: z.array(TextSegmentSchema).nullish(),
  appearance: z.object({
    background_color: nstr,
    text_color: nstr,
    mark_color: nstr,
    gridlines: nbool,
    zero_line: nbool,
    axis_line: nbool,
    header_visible: nbool,
    value_font_size_pt: nnum,
    value_bold: nbool,
  }),
  fallbacks: z.array(z.string()),
  diagnostics: z.array(z.object({ code: z.string(), severity: z.string(), message: z.string() })),
  source_refs: z.record(z.string(), SourceRefSchema),
})
export const ChartSpecsResponseSchema = z.object({
  dashboard_id: z.string(),
  workbook_id: z.string(),
  spec_version: z.string(),
  card_worksheets: z.record(z.string(), z.string()),
  specs: z.array(ChartSpecSchema),
})

// ------------------------------------------------------------------ execution
export const ResultColumnSchema = z.object({
  name: z.string(),
  sql_type: z.string(),
  json_type: z.string(),
  role: z.enum(['dimension', 'measure']),
  caption: z.string(),
  field_instance: z.string(),
  hidden: z.boolean(),
})
export const ExecuteResponseSchema = z.object({
  query_id: z.string(),
  card_id: nstr,
  workbook_id: z.string(),
  worksheet: z.object({ id: z.string(), name: z.string() }),
  status: z.literal('ok'),
  columns: z.array(ResultColumnSchema),
  rows: z.array(z.array(z.unknown())),
  row_count: z.number(),
  offset: z.number(),
  limit: z.number(),
  has_more: z.boolean(),
  next_offset: nnum,
  parameters: z.looseObject({ effective: z.record(z.string(), z.unknown()) }),
  data_provenance: z.object({
    label: z.string(),
    synthetic: z.boolean(),
    statement: z.string(),
    sources: z.array(z.unknown()),
    tableau_snapshot: z.object({
      extract_update_time: nstr,
      results_validated_against_snapshot: z.boolean(),
      note: z.string(),
    }),
  }),
  diagnostics: z.array(z.object({ code: z.string(), severity: z.string(), message: z.string() })),
})
export const ErrorBodySchema = z.object({
  error: z.object({ code: z.string(), message: z.string(), details: z.record(z.string(), z.unknown()).default({}) }),
})

// ------------------------------------------------------------------ types
export type DashboardSummary = z.infer<typeof DashboardSummarySchema>
export type DashboardList = z.infer<typeof DashboardListSchema>
export type LayoutComponent = z.infer<typeof LayoutComponentSchema>
export type LayoutDashboard = z.infer<typeof LayoutDashboardSchema>
export type DashboardDetail = z.infer<typeof DashboardDetailSchema>
export type RuntimeParameter = z.infer<typeof RuntimeParameterSchema>
export type CardEntry = z.infer<typeof CardEntrySchema>
export type ControlEntry = z.infer<typeof ControlEntrySchema>
export type CardsResponse = z.infer<typeof CardsResponseSchema>
export type TextSegment = z.infer<typeof TextSegmentSchema>
export type TextStyle = z.infer<typeof TextStyleSchema>
export type NumberFormat = z.infer<typeof NumberFormatSchema>
export type AxisTitle = z.infer<typeof AxisTitleSchema>
export type ColorSpec = z.infer<typeof ColorSpecSchema>
export type MeasureBinding = z.infer<typeof MeasureBindingSchema>
export type ChartSpec = z.infer<typeof ChartSpecSchema>
export type ChartKind = z.infer<typeof ChartKindSchema>
export type ChartSpecsResponse = z.infer<typeof ChartSpecsResponseSchema>
export type ResultColumn = z.infer<typeof ResultColumnSchema>
export type ExecuteResponse = z.infer<typeof ExecuteResponseSchema>
export type ErrorBody = z.infer<typeof ErrorBodySchema>
