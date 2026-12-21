import { Box, Chip, Grid, Paper, Tooltip, Typography } from '@mui/material'
import { useTheme } from '@mui/material/styles'
import type { Overview, Tile } from '../../api/plan'
import { formatPoints, formatQuantity, formatRatio, formatSignedQuantity } from '../../lib/format'
import { isRatio, useLabels } from '../../lib/labels'

function Sparkline({ values }: { values: (number | null)[] }) {
  const color = useTheme().palette.primary.main
  const points = values.filter((v): v is number => v !== null)
  if (points.length < 2) return null
  const min = Math.min(...points), max = Math.max(...points), span = max - min || 1
  const path = points.map((v, i) => `${(i / (points.length - 1)) * 100},${28 - ((v - min) / span) * 26 - 1}`).join(' ')
  return (
    <svg viewBox="0 0 100 28" preserveAspectRatio="none" width="100%" height="28" aria-hidden>
      <polyline points={path} fill="none" stroke={color} strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
    </svg>
  )
}

function deltaColor(tile: Tile): 'success' | 'error' | 'default' {
  if (tile.change === null || tile.change === 0 || tile.better === 'neutral') return 'default'
  const good = tile.better === 'higher' ? tile.change > 0 : tile.change < 0
  return good ? 'success' : 'error'
}

/** Five KPI tiles with the engine's change vs Baseline and a weekly trend (Streamlit _kpi_tiles). */
export default function KpiTiles({ data, metrics }: { data: Overview; metrics?: readonly string[] }) {
  const { t, metric, metricHelp } = useLabels()
  return (
    <Grid container spacing={1.5} sx={{ mb: 2 }}>
      {data.tiles.filter((tile) => !metrics || metrics.includes(tile.metric)).map((tile) => {
        const ratio = isRatio(tile.metric)
        const delta = tile.change === null ? null : ratio ? formatPoints(tile.change) : formatSignedQuantity(tile.change)
        return (
          <Grid key={tile.metric} size={{ xs: 6, md: 12 / 5 }}>
            <Paper sx={{ p: 1.5, height: '100%' }} data-testid={`kpi-${tile.metric}`}>
              <Tooltip title={metricHelp(tile.metric) ?? ''} placement="top-start">
                <Typography variant="body2" color="text.secondary" noWrap>{metric(tile.metric)}</Typography>
              </Tooltip>
              <Typography sx={{ fontSize: '1.7rem', fontWeight: 600, lineHeight: 1.3 }}>
                {ratio ? formatRatio(tile.value) : formatQuantity(tile.value)}
              </Typography>
              <Box sx={{ minHeight: 24 }}>
                {delta && <Chip size="small" color={deltaColor(tile)} variant="outlined" label={`${delta} ${t('shell.kpi.vs_baseline')}`} />}
              </Box>
              <Sparkline values={tile.trend} />
            </Paper>
          </Grid>
        )
      })}
    </Grid>
  )
}

export function EnterpriseKpis({ kpis }: { kpis: Record<string, number | null> }) {
  const { t } = useLabels()
  const pct = (v: number | null) => (v === null ? '—' : `${(v * 100).toFixed(1)}%`)
  const whole = (v: number | null) => (v === null ? '—' : formatQuantity(Math.round(v)))
  const items = [
    { label: 'ent.kpi.material_availability', value: pct(kpis.Material_Availability_Rate), help: t('ent.kpi.material_availability_help') },
    { label: 'ent.kpi.line_utilization', value: pct(kpis.Line_Production_Utilization), help: t('ent.kpi.line_utilization_help') },
    { label: 'ent.kpi.changeover_loss', value: pct(kpis.Changeover_Loss_Pct), help: t('ent.kpi.changeover_loss_help') },
    { label: 'ent.kpi.material_products', value: kpis.Material_Affected_Products == null ? '—' : String(kpis.Material_Affected_Products),
      help: t('ent.kpi.material_products_help', { material: whole(kpis.Unmet_Material_Qty), line: whole(kpis.Unmet_Line_Capacity_Qty),
        changeover: whole(kpis.Unmet_Changeover_Qty) }) },
    { label: 'ent.kpi.planned_pos', value: String(kpis.Planned_PO_Count ?? '—'), help: t('ent.kpi.planned_pos_help'),
      note: kpis.Past_Due_Release_Count ? t('ent.kpi.past_due', { n: kpis.Past_Due_Release_Count }) : null },
  ]
  return (
    <Paper sx={{ p: 2, mb: 2 }}>
      <Typography variant="h4" component="h2" sx={{ mb: 1 }}>{t('ent.kpi.title')}</Typography>
      <Grid container spacing={2}>
        {items.map((item) => (
          <Grid key={item.label} size={{ xs: 6, md: 12 / 5 }}>
            <Tooltip title={item.help} placement="top-start">
              <Typography variant="body2" color="text.secondary">{t(item.label)}</Typography>
            </Tooltip>
            <Typography sx={{ fontSize: '1.5rem', fontWeight: 600 }}>{item.value}</Typography>
            {item.note && <Chip size="small" color="error" variant="outlined" label={item.note} />}
          </Grid>
        ))}
      </Grid>
    </Paper>
  )
}
