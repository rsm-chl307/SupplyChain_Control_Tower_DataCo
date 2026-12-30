import { Box, Button, Stack, Typography } from '@mui/material'
import { useTheme } from '@mui/material/styles'
import { useMemo } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import type { Overview } from '../../api/plan'
import { formatQuantity, formatRatio, shortWeek } from '../../lib/format'
import { HEAT_COLORS, HEAT_GRADIENT, heatPosition } from '../../lib/heat'
import { withReturn } from '../../lib/contextLinks'
import { useLabels } from '../../lib/labels'
import Card from '../Card'
import EChart from '../charts/EChart'

/** Plant × week utilization grid; "!" marks bottleneck weeks; a click opens the root cause on Risks. */
export default function CapacityHeatmap({ data }: { data: Overview }) {
  const { t, metric } = useLabels()
  const navigate = useNavigate()
  const { pathname, search } = useLocation()
  const from = `${pathname}${search}`
  const theme = useTheme()
  const weeks = useMemo(() => [...new Set(data.heatmap.map((c) => c.Order_Date))].sort(), [data.heatmap])
  const plants = useMemo(() => [...new Set(data.heatmap.map((c) => c.Plant_ID))].sort(), [data.heatmap])

  const option = useMemo(() => ({
    grid: { left: 8, right: 8, top: 4, bottom: 24, containLabel: true },
    xAxis: { type: 'category', data: weeks.map(shortWeek), axisTick: { show: false }, axisLine: { show: false }, splitArea: { show: false } },
    yAxis: { type: 'category', data: plants, inverse: true, axisTick: { show: false }, axisLine: { show: false } },
    // ECharts needs a visualMap for heat maps; hidden, the legend below is drawn separately.
    visualMap: { show: false, min: 0, max: 1, dimension: 2, inRange: { color: HEAT_COLORS } },
    tooltip: {
      formatter: (p: { data: { cell: (typeof data.heatmap)[number] } }) => {
        const c = p.data.cell
        return [`${t('shell.overview.heatmap.plant')}: ${c.Plant_ID}`, `${t('shell.unit.week')}: ${c.Order_Date}`,
          `${metric('Capacity_Utilization')}: ${formatRatio(c.Capacity_Utilization)}`,
          `${metric('Demand_Fulfillment_Rate')}: ${formatRatio(c.Demand_Fulfillment_Rate)}`,
          `${metric('Ending_Backlog')}: ${formatQuantity(c.Ending_Backlog)}`].join('<br/>')
      },
    },
    series: [{
      type: 'heatmap', cursor: 'pointer',
      data: data.heatmap.map((c) => ({
        value: [weeks.indexOf(c.Order_Date), plants.indexOf(c.Plant_ID), heatPosition(c.Capacity_Utilization)], cell: c,
        itemStyle: { borderColor: theme.palette.background.paper, borderWidth: 2, borderRadius: 3 },
        label: { show: (c.Bottleneck_Plant_Weeks ?? 0) > 0, formatter: '!', color: '#ffffff', fontWeight: 'bold', fontSize: 13 },
      })),
      emphasis: { itemStyle: { borderColor: theme.palette.text.primary } },
    }],
  }), [data.heatmap, weeks, plants, t, metric, theme])

  const onClick = (params: { data?: unknown }) => {
    const cell = (params.data as { cell?: { Plant_ID: string; Order_Date: string } } | undefined)?.cell
    if (cell) navigate(withReturn(`/investigation?scenario=${encodeURIComponent(data.scenario)}&plant=${encodeURIComponent(cell.Plant_ID)}&week=${encodeURIComponent(cell.Order_Date)}`, from))
  }

  return (
    <Card title={t('shell.overview.heatmap_title')} sx={{ height: '100%' }}>
      {data.heatmap.length === 0 ? <Typography color="text.secondary">{t('shell.overview.no_risks')}</Typography> : (
        <>
          <EChart option={option} height={40 * plants.length + 40} ariaLabel={t('shell.overview.heatmap_title')} onClick={onClick} />
          <Stack direction="row" spacing={1} sx={{ alignItems: 'center', my: 1 }}>
            <Typography variant="caption">0%</Typography>
            <Box sx={{ width: 220, height: 10, borderRadius: 1, background: HEAT_GRADIENT }} aria-hidden />
            <Typography variant="caption">100% · {metric('Capacity_Utilization')}</Typography>
          </Stack>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>{t('shell.overview.heatmap_caption')}</Typography>
          <Stack direction="row" spacing={1} sx={{ flexWrap: 'wrap', rowGap: 1 }}>
            {data.plants.map((p) => (
              <Button key={p.plant} size="small" variant="outlined" component={Link}
                to={withReturn(`/capacity?scenario=${encodeURIComponent(data.scenario)}&plant=${encodeURIComponent(p.plant)}`, from)}
                color={p.weeks ? 'error' : 'inherit'} sx={{ textTransform: 'none' }}>
                {t('shell.overview.plant_line', { plant: p.plant, util: formatRatio(p.utilization), weeks: p.weeks, total: p.total })}
              </Button>
            ))}
          </Stack>
        </>
      )}
    </Card>
  )
}
