import { useMemo } from 'react'
import { useTheme } from '@mui/material/styles'
import { formatQuantity, shortWeek } from '../../lib/format'
import { useLabels } from '../../lib/labels'
import Card from '../Card'
import EChart from '../charts/EChart'

const SERIES = ['Ending_Inventory', 'Ending_Backlog', 'Lost_Sales_Qty'] as const

/** Weekly ending inventory, backlog and lost sales (Streamlit ui_shell.weekly_line_chart). */
export default function WeeklyChart({ weekly }: { weekly: Record<string, number | string | null>[] }) {
  const { t, metric } = useLabels()
  const theme = useTheme()
  const option = useMemo(() => ({
    color: [theme.palette.success.main, theme.palette.warning.main, theme.palette.error.main],
    grid: { left: 8, right: 16, top: 36, bottom: 40, containLabel: true },
    legend: { bottom: 0 },
    tooltip: { trigger: 'axis', valueFormatter: (v: number) => formatQuantity(v) },
    xAxis: { type: 'category', name: t('shell.unit.week'), nameLocation: 'middle', nameGap: 26,
      data: weekly.map((w) => shortWeek(String(w.Order_Date))) },
    yAxis: { type: 'value', name: t('shell.unit.units') },
    series: SERIES.map((s) => ({ type: 'line', name: metric(s), symbolSize: 5, data: weekly.map((w) => w[s]) })),
  }), [weekly, t, metric, theme])
  return (
    <Card title={t('shell.overview.chart_title')} sx={{ mb: 2 }}>
      <EChart option={option} height={280} ariaLabel={t('shell.overview.chart_title')} />
    </Card>
  )
}
