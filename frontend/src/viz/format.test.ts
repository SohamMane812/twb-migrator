import { describe, expect, it } from 'vitest'
import type { NumberFormat } from '../api/schemas'
import { formatNumber, formatValue, NULL_TEXT, toNumber } from './format'

const f = (o: Partial<NumberFormat>): NumberFormat => ({ raw: null, decimals: 1, thousands: true, percent: false, prefix: '', suffix: '', source: 't', ...o })

describe('format', () => {
  it('accepts numbers and decimal strings only', () => {
    expect(toNumber(1.5)).toBe(1.5)
    expect(toNumber('2.25')).toBe(2.25)
    expect(toNumber('')).toBeNull()
    expect(toNumber('abc')).toBeNull()
    expect(toNumber(Number.NaN)).toBeNull()
    expect(toNumber(null)).toBeNull()
  })

  it('applies decimals, grouping, percent, prefix and suffix', () => {
    expect(formatNumber(1234.567, f({}))).toBe('1,234.6')
    expect(formatNumber(1234.567, f({ thousands: false, decimals: 0 }))).toBe('1235')
    expect(formatNumber(0.256, f({ percent: true }))).toBe('25.6%')
    expect(formatNumber(5, f({ prefix: '$', suffix: ' k', decimals: 2 }))).toBe('$5.00 k')
  })

  it('uses a neutral default without a format', () => {
    expect(formatNumber(3.14159)).toBe('3.14')
  })

  it('shows nulls as the null marker', () => {
    expect(formatNumber(null)).toBe(NULL_TEXT)
    expect(formatValue(undefined, 'string')).toBe(NULL_TEXT)
  })

  it('formats by json type', () => {
    expect(formatValue('2024-01-01', 'string')).toBe('2024-01-01')
    expect(formatValue('1000.5', 'decimal-string', f({}))).toBe('1,000.5')
  })
})
