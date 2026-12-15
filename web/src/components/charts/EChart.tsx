import { useTheme } from '@mui/material/styles'
import { BarChart, HeatmapChart, LineChart } from 'echarts/charts'
import {
  GridComponent, LegendComponent, MarkLineComponent, TitleComponent, TooltipComponent, VisualMapComponent,
} from 'echarts/components'
import * as echarts from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { useEffect, useRef } from 'react'

echarts.use([BarChart, HeatmapChart, LineChart, GridComponent, LegendComponent, MarkLineComponent, TitleComponent,
  TooltipComponent, VisualMapComponent, CanvasRenderer])

export type EChartsOption = echarts.EChartsCoreOption
interface Props {
  option: EChartsOption
  height: number
  ariaLabel: string
  onClick?: (params: { data?: unknown; dataIndex: number; seriesIndex?: number }) => void
}

/** Thin ECharts wrapper: one instance per element, resized with its container, themed light/dark. */
export default function EChart({ option, height, ariaLabel, onClick }: Props) {
  const ref = useRef<HTMLDivElement>(null)
  const chart = useRef<echarts.ECharts | null>(null)
  const dark = useTheme().palette.mode === 'dark'

  useEffect(() => {
    if (!ref.current) return
    const instance = echarts.init(ref.current, dark ? 'dark' : undefined, { renderer: 'canvas' })
    chart.current = instance
    const observer = new ResizeObserver(() => instance.resize())
    observer.observe(ref.current)
    return () => { observer.disconnect(); instance.dispose(); chart.current = null }
  }, [dark])

  useEffect(() => {
    chart.current?.setOption({ backgroundColor: 'transparent', ...option }, true)
  }, [option, dark])

  useEffect(() => {
    const instance = chart.current
    if (!instance || !onClick) return
    const handler = (params: unknown) => onClick(params as { data?: unknown; dataIndex: number })
    instance.on('click', handler)
    return () => { instance.off('click', handler) }
  }, [onClick, dark])

  return <div ref={ref} role="img" aria-label={ariaLabel} style={{ width: '100%', height }} />
}
