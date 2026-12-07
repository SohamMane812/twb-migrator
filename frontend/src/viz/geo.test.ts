import { describe, expect, it, vi } from 'vitest'

vi.mock('echarts', () => ({ registerMap: vi.fn(), init: vi.fn() }))

import { matchNames } from './geo'

describe('matchNames', () => {
  it('matches exactly and reports unmatched names once, ignoring nulls', () => {
    const r = matchNames(['France', 'Atlantis', null, '', 'Atlantis', 'france'], ['France', 'Spain'])
    expect(r.matched).toEqual(['France'])
    expect(r.unmatched).toEqual(['Atlantis', 'france'])
  })
})
