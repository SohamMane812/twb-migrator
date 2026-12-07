// @vitest-environment node
/**
 * Guard: application code must not mention any specific workbook. Everything workbook-specific
 * has to arrive through the API. Tests and fixtures are excluded from the scan.
 */
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs'
import { join, relative, resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

// npm scripts run from frontend/, so src/ is resolved from the working directory.
// (Not import.meta.url: under jsdom the global URL is jsdom's and node's fileURLToPath rejects it.)
const SRC = resolve(process.cwd(), 'src')

const FORBIDDEN = [
  'British Airways',
  'ba_reviews',
  'Countries.csv',
  '40195db4',
  'q_3163908f',
  'Pick a metric',
  'Selected Metric',
  'Calculation_467529988195790848',
  '1pcnwoo1g4pvph10ksfk00hadk1e',
  'Aircraft (group)',
  '22222222-',
  'ByMonth',
  'synthetic_sales',
]

function walk(dir: string, out: string[] = []): string[] {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name)
    if (statSync(p).isDirectory()) {
      if (name === 'test' || name === 'node_modules') continue
      walk(p, out)
    } else if (/\.(ts|tsx|css)$/.test(name) && !/\.test\.tsx?$/.test(name)) {
      out.push(p)
    }
  }
  return out
}

describe('no workbook-specific code', () => {
  const files = existsSync(SRC) ? walk(SRC) : []
  it('finds src/ (run npm test from the frontend folder)', () => {
    expect(existsSync(SRC)).toBe(true)
  })
  it('scans the application sources', () => {
    expect(files.length).toBeGreaterThan(10)
  })
  it.each(FORBIDDEN)('no source file contains %s', (needle) => {
    const hits = files.filter((f) => readFileSync(f, 'utf8').includes(needle)).map((f) => relative(SRC, f))
    expect(hits).toEqual([])
  })
})
