/**
 * Number formatting from ChartSpec NumberFormat (parsed from Tableau text-format strings).
 * Locale is fixed to en-US so output is identical on every machine (documented fallback:
 * the workbook's display locale is not applied).
 */
import type { NumberFormat } from '../api/schemas'

export const NUMBER_LOCALE = 'en-US'
export const NULL_TEXT = '—'

export function toNumber(v: unknown): number | null {
  if (typeof v === 'number') return Number.isFinite(v) ? v : null
  if (typeof v === 'string' && v.trim() !== '' && Number.isFinite(Number(v))) return Number(v) // decimal-string
  return null
}

export function formatNumber(v: unknown, fmt?: NumberFormat | null): string {
  const n = toNumber(v)
  if (n === null) return v === null || v === undefined ? NULL_TEXT : String(v)
  if (!fmt || fmt.decimals === null || fmt.decimals === undefined) {
    return new Intl.NumberFormat(NUMBER_LOCALE, { maximumFractionDigits: 2 }).format(n)
  }
  const value = fmt.percent ? n * 100 : n
  const body = new Intl.NumberFormat(NUMBER_LOCALE, {
    minimumFractionDigits: fmt.decimals,
    maximumFractionDigits: fmt.decimals,
    useGrouping: fmt.thousands,
  }).format(value)
  return `${fmt.prefix}${body}${fmt.percent ? '%' : ''}${fmt.suffix}`
}

export function formatValue(v: unknown, jsonType: string | undefined, fmt?: NumberFormat | null): string {
  if (v === null || v === undefined) return NULL_TEXT
  if (jsonType === 'number' || jsonType === 'integer' || jsonType === 'decimal-string') return formatNumber(v, fmt)
  return String(v)
}
