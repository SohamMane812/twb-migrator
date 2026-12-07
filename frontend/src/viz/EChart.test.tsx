import { render } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { TestResizeObserver } from '../test/setup'

// vi.mock is hoisted above imports, so the shared mock instance must be hoisted too.
const instance = vi.hoisted(() => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() }))
vi.mock('echarts', () => ({ init: vi.fn(() => instance), registerMap: vi.fn() }))

import * as echarts from 'echarts'
import { EChart } from './EChart'

describe('EChart', () => {
  it('initialises with the SVG renderer, sets the option and resizes with its container', () => {
    const option = { series: [] }
    const { unmount, getByTestId } = render(<EChart option={option} label="chart" />)
    expect(getByTestId('echart').getAttribute('aria-label')).toBe('chart')
    expect(echarts.init).toHaveBeenCalledWith(expect.any(HTMLElement), undefined, { renderer: 'svg' })
    expect(instance.setOption).toHaveBeenCalledWith(option, true)
    const ro = TestResizeObserver.instances.at(-1)!
    ro.trigger()
    expect(instance.resize).toHaveBeenCalled()
    unmount()
    expect(instance.dispose).toHaveBeenCalled()
  })
})
