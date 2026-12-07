/** Resolve ChartSpec text segments (titles, axis titles, tooltips) to display strings. */
import type { TextSegment } from '../api/schemas'

export type ValueLookup = (column: string) => string | undefined

export function parameterText(seg: TextSegment, params: Record<string, unknown>): string {
  const live = seg.runtime_parameter ? params[seg.runtime_parameter] : undefined
  const v = live !== undefined ? live : seg.default
  return v === null || v === undefined ? '' : String(v)
}

export function resolveSegments(segments: TextSegment[] | null | undefined, params: Record<string, unknown>, lookup?: ValueLookup): string {
  if (!segments) return ''
  return segments
    .map((s) => {
      if (s.parameter_id) return parameterText(s, params)
      if (s.column) return lookup?.(s.column) ?? ''
      return s.text ?? ''
    })
    .join('')
}
