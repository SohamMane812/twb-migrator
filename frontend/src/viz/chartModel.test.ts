import { describe, expect, it } from 'vitest'
import { barResult, barSpec, kpiSpec, lineSpec, mapSpec, result } from '../test/fixtures/controlled'
import { buildChartModel, ChartBindingError } from './chartModel'

describe('buildChartModel', () => {
  it('binds category and measure columns by name, preserving row order', () => {
    const m = buildChartModel(barSpec, barResult)
    expect(m.category?.values).toEqual(['East', 'North', 'West', 'Atlantis'])
    expect(m.series[0].values).toEqual([130, 70, 70, 10])
    expect(m.series[0].min).toBe(10)
    expect(m.series[0].max).toBe(130)
    expect(m.category?.axisTitle).toBe('Region')
    expect(m.series[0].axisTitle).toBeNull() // hidden in the spec
  })

  it('is independent of column order in the result', () => {
    const swapped = result(
      [
        ['sum_sales', 'number', 'measure'],
        ['region', 'string', 'dimension'],
      ],
      [[5, 'East']],
    )
    const m = buildChartModel(barSpec, swapped)
    expect(m.category?.values).toEqual(['East'])
    expect(m.series[0].values).toEqual([5])
  })

  it('throws ChartBindingError when a spec column is missing (no silent blank chart)', () => {
    const r = result([['region', 'string', 'dimension']], [['East']])
    expect(() => buildChartModel(barSpec, r)).toThrow(ChartBindingError)
  })

  it('builds KPI values from the first row with their formats', () => {
    const r = result(
      [
        ['sum_sales', 'number', 'measure'],
        ['cnt', 'number', 'measure'],
      ],
      [[1234.56, 7]],
    )
    const m = buildChartModel(kpiSpec, r)
    expect(m.kpis.map((k) => k.text)).toEqual(['1,234.6', '7'])
  })

  it('keeps temporal categories as values for a time axis', () => {
    const r = result(
      [
        ['tmn_date', 'string', 'dimension'],
        ['sum_sales', 'number', 'measure'],
      ],
      [
        ['2024-01-01', 1],
        ['2024-02-01', null],
      ],
    )
    const m = buildChartModel(lineSpec, r)
    expect(m.category?.temporal).toBe(true)
    expect(m.series[0].values).toEqual([1, null])
  })

  it('resolves tooltip segments with formatted values', () => {
    const r = result(
      [
        ['place', 'string', 'dimension'],
        ['sum_sales', 'number', 'measure'],
        ['cnt', 'number', 'measure'],
      ],
      [['France', 1500, 3]],
    )
    const m = buildChartModel(mapSpec, r)
    expect(m.tooltips).toEqual(['France\nSales: 1,500.0'])
  })
})
