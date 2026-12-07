/**
 * Geography for map ChartSpecs.
 *
 * Tableau generates map geometry itself; the TWB contains none. The renderer substitutes
 * Natural Earth 1:110m country shapes (public domain, via the `world-atlas` package) and matches
 * the query's geographic column to shape names exactly. Unmatched names are reported, never
 * re-mapped silently. Loaded lazily so non-map dashboards never download it.
 */
import * as echarts from 'echarts'
import { WORLD_MAP_NAME } from './echartsAdapter'

export const GEOGRAPHY_SOURCE = 'Natural Earth 1:110m countries (world-atlas 2.0.2), not Tableau geometry'

let loading: Promise<string[]> | null = null

export function loadWorldGeometry(): Promise<string[]> {
  if (!loading) {
    loading = (async () => {
      const [topo, topojson] = await Promise.all([import('world-atlas/countries-110m.json'), import('topojson-client')])
      const topology = ((topo as { default?: unknown }).default ?? topo) as {
        objects: Record<string, unknown>
      }
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const fc = topojson.feature(topology as any, topology.objects.countries as any) as unknown as {
        features: { properties?: { name?: string } }[]
      }
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      echarts.registerMap(WORLD_MAP_NAME, fc as any)
      return fc.features.map((f) => f.properties?.name ?? '').filter(Boolean)
    })().catch((e) => {
      loading = null
      throw e
    })
  }
  return loading
}

export function matchNames(values: (string | number | null)[], available: string[]): { matched: string[]; unmatched: string[] } {
  const known = new Set(available)
  const matched: string[] = []
  const unmatched: string[] = []
  for (const v of values) {
    if (v === null || v === '') continue
    const s = String(v)
    ;(known.has(s) ? matched : unmatched).push(s)
  }
  return { matched, unmatched: Array.from(new Set(unmatched)) }
}
