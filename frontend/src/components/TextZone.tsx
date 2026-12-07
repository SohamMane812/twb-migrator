/**
 * Tableau text object: formatted-text runs -> spans. Run attributes used: bold, italic,
 * underline, fontsize (points), fontcolor, fontname, fontalignment (0 left, 1 center, 2 right).
 * Absent attributes use the documented fallback (10pt, system font, left).
 */
import type { CSSProperties } from 'react'
import type { ZoneRenderProps } from '../registry/types'

export const TEXT_FALLBACK_PT = 10
const ALIGN: Record<string, CSSProperties['textAlign']> = { '0': 'left', '1': 'center', '2': 'right' }

function runStyle(a: Record<string, string>): CSSProperties {
  return {
    fontWeight: a.bold === 'true' ? 700 : undefined,
    fontStyle: a.italic === 'true' ? 'italic' : undefined,
    textDecoration: a.underline === 'true' ? 'underline' : undefined,
    fontSize: a.fontsize ? `${Number(a.fontsize)}pt` : undefined,
    color: a.fontcolor,
  }
}

export function TextZone({ component }: ZoneRenderProps) {
  const runs = component.content?.text?.runs ?? []
  const first = runs[0]?.attributes ?? {}
  return (
    <div className="text-zone" style={{ textAlign: ALIGN[first.fontalignment ?? ''] ?? 'left', fontSize: `${TEXT_FALLBACK_PT}pt` }}>
      {runs.map((r, i) => (
        <span key={i} style={runStyle(r.attributes)}>
          {r.text.replace(/Æ\n/g, '\n')}
        </span>
      ))}
    </div>
  )
}
