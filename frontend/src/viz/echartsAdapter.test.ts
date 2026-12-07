import { describe, expect, it } from 'vitest'
import { barResult, barSpec, facetSpec, kpiSpec, lineSpec, mapSpec, result } from '../test/fixtures/controlled'
import { buildChartModel } from './chartModel'
import { escapeHtml, toEChartsOption, WORLD_MAP_NAME } from './echartsAdapter'

type Rec = Record<string, unknown>
const arr = (v: unknown) => v as Rec[]

describe('toEChartsOption', () => {
  it('draws a horizontal bar with the category on an inverse y axis and a sequential visualMap', () => {
    const o = toEChartsOption(buildChartModel(barSpec, barResult)) as Rec
    const y = arr(o.yAxis)[0]
    expect(y.type).toBe('category')
    expect(y.inverse).toBe(true)
    expect(y.data).toEqual(['East', 'North', 'West', 'Atlantis'])
    expect(arr(o.series)[0].type).toBe('bar')
    const vm = arr(o.visualMap)[0]
    expect(vm.min).toBe(10)
    expect(vm.max).toBe(130)
    expect((vm.inRange as Rec).color).toEqual(['#ffffff', '#000000'])
    expect(o.animation).toBe(false)
  })

  it('creates one grid per measure for facet_columns', () => {
    const r = result(
      [
        ['region', 'string', 'dimension'],
        ['sum_sales', 'number', 'measure'],
        ['cnt', 'number', 'measure'],
      ],
      [
        ['East', 1, 2],
        ['West', 3, 4],
      ],
    )
    const o = toEChartsOption(buildChartModel(facetSpec, r)) as Rec
    expect(arr(o.grid)).toHaveLength(2)
    expect(arr(o.series).map((s) => s.xAxisIndex)).toEqual([0, 1])
    expect(arr(o.visualMap)).toHaveLength(2)
  })

  it('uses a time axis and the fixed colour for a temporal line', () => {
    const r = result(
      [
        ['tmn_date', 'string', 'dimension'],
        ['sum_sales', 'number', 'measure'],
      ],
      [['2024-01-01', 5]],
    )
    const o = toEChartsOption(buildChartModel(lineSpec, r)) as Rec
    expect((o.xAxis as Rec).type).toBe('time')
    const s = arr(o.series)[0]
    expect(s.data).toEqual([['2024-01-01', 5]])
    expect((s.lineStyle as Rec).color).toBe('#013220')
  })

  it('maps names to the registered world shapes and colours by the colour measure', () => {
    const r = result(
      [
        ['place', 'string', 'dimension'],
        ['sum_sales', 'number', 'measure'],
        ['cnt', 'number', 'measure'],
      ],
      [
        ['France', 10, 1],
        ['Spain', 20, 2],
      ],
    )
    const o = toEChartsOption(buildChartModel(mapSpec, r)) as Rec
    const s = arr(o.series)[0]
    expect(s.map).toBe(WORLD_MAP_NAME)
    expect(s.data).toEqual([
      { name: 'France', value: 10 },
      { name: 'Spain', value: 20 },
    ])
  })

  it('refuses kinds that are not ECharts charts', () => {
    const r = result([['sum_sales', 'number', 'measure'], ['cnt', 'number', 'measure']], [[1, 2]])
    expect(() => toEChartsOption(buildChartModel(kpiSpec, r))).toThrow(/No ECharts adapter/)
  })

  it('escapes tooltip HTML', () => {
    expect(escapeHtml('<b>"x" & \'y\'</b>')).toBe('&lt;b&gt;&quot;x&quot; &amp; &#39;y&#39;&lt;/b&gt;')
  })
})
