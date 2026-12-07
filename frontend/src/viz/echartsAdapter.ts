/**
 * ChartModel -> ECharts option. The only module that knows ECharts' option format.
 *
 * Fidelity notes (see docs/PHASE5.md): category order is the SQL order (Tableau's sort),
 * horizontal bars list the first row at the top like Tableau, animation is off, and anything
 * the ChartSpec does not state (fonts, default palette, axis styling) uses ECharts defaults.
 */
import type { EChartsOption } from 'echarts'
import type { ColorSpec } from '../api/schemas'
import type { ChartModel, SeriesModel } from './chartModel'
import { formatNumber } from './format'

export const WORLD_MAP_NAME = 'world-110m'
export const FONT_FAMILY = 'system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif'

type AnyRecord = Record<string, unknown>

function visualMapFor(s: SeriesModel, seriesIndex: number): AnyRecord | null {
  if (s.color.mode !== 'sequential' || s.min === null || s.max === null) return null
  const colors = s.color.colors.length ? s.color.colors : undefined
  return {
    type: 'continuous',
    show: false,
    seriesIndex,
    min: s.min,
    max: s.max === s.min ? s.min + 1 : s.max,
    ...(colors ? { inRange: { color: colors } } : {}),
  }
}

function fixedColor(c: ColorSpec): string | undefined {
  return c.mode === 'fixed' && c.colors.length ? c.colors[0] : undefined
}

function valueLabel(s: SeriesModel, position: string): AnyRecord {
  return {
    show: s.labels,
    position,
    fontFamily: FONT_FAMILY,
    formatter: (p: { value: unknown }) => {
      const v = Array.isArray(p.value) ? p.value[p.value.length - 1] : p.value
      return formatNumber(v, s.format)
    },
  }
}

function axisStyle(m: ChartModel): AnyRecord {
  return {
    axisLine: { show: m.appearance.axis_line !== false },
    axisTick: { show: m.appearance.axis_line !== false },
    splitLine: { show: m.appearance.gridlines !== false },
    axisLabel: { fontFamily: FONT_FAMILY },
  }
}

function tooltip(m: ChartModel, trigger: 'item' | 'axis'): AnyRecord {
  if (m.tooltips) {
    const lines = m.tooltips
    return {
      trigger: 'item',
      formatter: (p: { dataIndex?: number }) => escapeHtml(lines[p.dataIndex ?? 0] ?? '').replace(/\n/g, '<br/>'),
    }
  }
  return { trigger, valueFormatter: (v: unknown) => formatNumber(v, m.series[0]?.format ?? null) }
}

export function escapeHtml(s: string): string {
  return s.replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[ch] as string)
}

function barOption(m: ChartModel): EChartsOption {
  const cats = (m.category?.values ?? []).map((v) => (v === null ? 'Null' : String(v)))
  const horizontal = m.orientation !== 'vertical'
  const values = m.series.filter((s) => s.role === 'value')
  const facets = m.layout === 'facet_columns' || m.layout === 'facet_rows' ? values.length : 1
  const grids: AnyRecord[] = []
  const catAxes: AnyRecord[] = []
  const valAxes: AnyRecord[] = []
  const series: AnyRecord[] = []
  const visualMaps: AnyRecord[] = []
  const gap = 2
  values.forEach((s, i) => {
    const g = facets > 1 ? i : 0
    if (facets > 1 || i === 0) {
      const span = 100 / facets
      grids.push(
        horizontal
          ? { left: `${g * span + (g === 0 ? 1 : gap)}%`, width: `${span - gap * 1.5}%`, top: 24, bottom: 24, containLabel: true }
          : { top: `${g * span + gap}%`, height: `${span - gap * 2}%`, left: 40, right: 16, containLabel: true },
      )
      catAxes.push({
        type: 'category',
        gridIndex: g,
        data: cats,
        inverse: horizontal,
        name: g === 0 ? m.category?.axisTitle ?? undefined : undefined,
        axisLabel: { show: g === 0 || !horizontal, fontFamily: FONT_FAMILY },
        axisLine: { show: m.appearance.axis_line !== false },
        axisTick: { show: false },
      })
      valAxes.push({ type: 'value', gridIndex: g, name: s.axisTitle ?? undefined, nameLocation: 'middle', nameGap: 24, ...axisStyle(m) })
    }
    const color = fixedColor(s.color)
    series.push({
      type: 'bar',
      name: s.caption,
      data: s.values,
      xAxisIndex: g,
      yAxisIndex: g,
      ...(color ? { itemStyle: { color } } : {}),
      label: valueLabel(s, horizontal ? 'right' : 'top'),
    })
    const vm = visualMapFor(s, series.length - 1)
    if (vm) visualMaps.push(vm)
  })
  return {
    animation: false,
    textStyle: { fontFamily: FONT_FAMILY },
    grid: grids,
    xAxis: horizontal ? valAxes : catAxes,
    yAxis: horizontal ? catAxes : valAxes,
    series,
    ...(visualMaps.length ? { visualMap: visualMaps } : {}),
    tooltip: tooltip(m, 'axis'),
  } as EChartsOption
}

function lineOption(m: ChartModel): EChartsOption {
  const temporal = Boolean(m.category?.temporal)
  const xs = m.category?.values ?? []
  const series = m.series
    .filter((s) => s.role === 'value')
    .map((s) => {
      const color = fixedColor(s.color)
      return {
        type: 'line',
        name: s.caption,
        showSymbol: false,
        data: temporal ? xs.map((x, i) => [x, s.values[i]]) : s.values,
        ...(color ? { itemStyle: { color }, lineStyle: { color } } : {}),
        label: valueLabel(s, 'top'),
      }
    })
  const first = m.series[0]
  return {
    animation: false,
    textStyle: { fontFamily: FONT_FAMILY },
    grid: { left: 16, right: 16, top: 24, bottom: 16, containLabel: true },
    xAxis: {
      type: temporal ? 'time' : 'category',
      ...(temporal ? {} : { data: xs.map((v) => (v === null ? 'Null' : String(v))) }),
      name: m.category?.axisTitle ?? undefined,
      ...axisStyle(m),
      splitLine: { show: false },
    },
    yAxis: { type: 'value', name: first?.axisTitle ?? undefined, scale: true, ...axisStyle(m) },
    series,
    tooltip: tooltip(m, 'axis'),
  } as EChartsOption
}

function scatterOption(m: ChartModel): EChartsOption {
  const [x, y] = m.series
  return {
    animation: false,
    textStyle: { fontFamily: FONT_FAMILY },
    grid: { left: 16, right: 16, top: 24, bottom: 16, containLabel: true },
    xAxis: { type: 'value', name: x?.axisTitle ?? undefined, ...axisStyle(m) },
    yAxis: { type: 'value', name: y?.axisTitle ?? undefined, ...axisStyle(m) },
    series: [{ type: 'scatter', data: (x?.values ?? []).map((v, i) => [v, y?.values[i] ?? null]) }],
    tooltip: tooltip(m, 'item'),
  } as EChartsOption
}

function mapOption(m: ChartModel): EChartsOption {
  const names = (m.category?.values ?? []).map((v) => (v === null ? '' : String(v)))
  const colorSeries = m.series.find((s) => s.role === 'color') ?? m.series[0]
  const vm = colorSeries ? visualMapFor(colorSeries, 0) : null
  return {
    animation: false,
    textStyle: { fontFamily: FONT_FAMILY },
    series: [
      {
        type: 'map',
        map: WORLD_MAP_NAME,
        roam: false,
        name: colorSeries?.caption,
        data: names.map((name, i) => ({ name, value: colorSeries ? colorSeries.values[i] : null })),
        emphasis: { label: { show: false } },
      },
    ],
    ...(vm ? { visualMap: [vm] } : {}),
    tooltip: tooltip(m, 'item'),
  } as EChartsOption
}

export function toEChartsOption(m: ChartModel): EChartsOption {
  switch (m.kind) {
    case 'bar':
      return barOption(m)
    case 'line':
      return lineOption(m)
    case 'scatter':
      return scatterOption(m)
    case 'filled_map':
    case 'symbol_map':
      return mapOption(m)
    default:
      throw new Error(`No ECharts adapter for chart kind '${m.kind}'`)
  }
}
