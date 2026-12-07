/**
 * Thin React wrapper around one ECharts instance (SVG renderer, so CSS scaling stays crisp).
 * Re-renders on option change and resizes whenever its container changes size.
 */
import * as echarts from 'echarts'
import type { EChartsOption } from 'echarts'
import { useEffect, useRef } from 'react'

export function EChart({ option, label }: { option: EChartsOption; label: string }) {
  const el = useRef<HTMLDivElement>(null)
  const chart = useRef<ReturnType<typeof echarts.init> | null>(null)

  useEffect(() => {
    if (!el.current) return
    const instance = echarts.init(el.current, undefined, { renderer: 'svg' })
    chart.current = instance
    const ro = new ResizeObserver(() => instance.resize())
    ro.observe(el.current)
    return () => {
      ro.disconnect()
      instance.dispose()
      chart.current = null
    }
  }, [])

  useEffect(() => {
    chart.current?.setOption(option, true)
  }, [option])

  return <div ref={el} className="echart" role="img" aria-label={label} data-testid="echart" />
}
