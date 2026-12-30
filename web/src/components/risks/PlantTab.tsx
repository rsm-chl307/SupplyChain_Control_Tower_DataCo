import ArrowForwardIcon from '@mui/icons-material/ArrowForward'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import InfoOutlinedIcon from '@mui/icons-material/InfoOutlined'
import TableChartIcon from '@mui/icons-material/TableChart'
import {
  Accordion, AccordionDetails, AccordionSummary, Box, Button, Chip, FormControl, Grid, InputLabel, MenuItem,
  Select, Skeleton, Stack, Tooltip, Typography,
} from '@mui/material'
import { useTheme } from '@mui/material/styles'
import { useMemo } from 'react'
import { usePlant, type PlantCard, type PlantView } from '../../api/pages'
import type { Row } from '../../api/plan'
import { formatQuantity, formatRatio, shortWeek } from '../../lib/format'
import { useLabels } from '../../lib/labels'
import { unitText } from '../../lib/riskText'
import Card from '../Card'
import EChart from '../charts/EChart'
import DataTable from '../DataTable'
import MetricHelp from '../MetricHelp'

function Cards({ plants, chosen, onPlant }: { plants: PlantCard[]; chosen: string; onPlant: (plant: string) => void }) {
  const { t } = useLabels()
  return (
    <Grid container spacing={1.5} sx={{ mb: 2 }}>
      {plants.map((p) => (
        <Grid key={p.plant} size={{ xs: 12, sm: 6, md: 3 }}>
          <Button onClick={() => onPlant(p.plant)} aria-pressed={p.plant === chosen} data-testid={`plant-card-${p.plant}`}
            sx={{ width: '100%', height: '100%', display: 'block', textAlign: 'left', p: 1.5, color: 'text.primary',
              borderTop: 2, borderColor: p.plant === chosen ? 'primary.main' : 'divider', borderRadius: 0,
              '&:hover': { bgcolor: 'action.hover' } }}>
            <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
              <Typography sx={{ fontWeight: 600 }}>{p.plant}</Typography>
              <Chip size="small" color={p.short ? 'error' : 'success'} variant="outlined" label={p.short ? t('plant.card.short') : t('plant.card.ok')} />
            </Stack>
            <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>{t('plant.card.utilization')}<MetricHelp metric="Capacity_Utilization" /></Typography>
            <Typography sx={{ fontSize: '1.5rem', fontWeight: 600 }}>{formatRatio(p.utilization)}</Typography>
            <Typography variant="body2" color="text.secondary">
              {t('plant.card.detail', { short: p.short, weeks: p.weeks, unmet: formatQuantity(p.unmet), unit: unitText(p.unit, t) })}
              <MetricHelp helpKey="web.ia.help.capacity_shortage" />
            </Typography>
          </Button>
        </Grid>
      ))}
    </Grid>
  )
}

// A marked week stays in full colour; the text above the chart names it too.
const bar = (value: Row[string], shown: boolean) => ({ value, itemStyle: { opacity: shown ? 1 : 0.35 } })

function UtilizationChart({ view, week }: { view: PlantView; week: string | null }) {
  const { t, metric } = useLabels()
  const theme = useTheme()
  const option = useMemo(() => ({
    grid: { left: 8, right: 16, top: 30, bottom: 40, containLabel: true },
    legend: { bottom: 0, data: [t('plant.chart.short'), t('plant.chart.ok')] },
    tooltip: { trigger: 'axis', valueFormatter: (v: number) => formatRatio(v) },
    xAxis: { type: 'category', name: metric('Order_Date'), nameLocation: 'middle', nameGap: 26,
      data: view.weekly.map((r) => shortWeek(String(r.Order_Date))) },
    yAxis: { type: 'value', name: metric('Capacity_Utilization'), axisLabel: { formatter: (v: number) => `${Math.round(v * 100)}%` } },
    series: [
      { type: 'bar', stack: 'u', name: t('plant.chart.short'), itemStyle: { color: theme.palette.error.main },
        data: view.weekly.map((r) => bar(r.Short ? r.Capacity_Utilization : null, !week || r.Order_Date === week)) },
      { type: 'bar', stack: 'u', name: t('plant.chart.ok'), itemStyle: { color: theme.palette.primary.main },
        data: view.weekly.map((r) => bar(r.Short ? null : r.Capacity_Utilization, !week || r.Order_Date === week)) },
    ],
  }), [view, week, t, metric, theme])
  return <EChart option={option} height={260} ariaLabel={t('plant.weekly_title', { plant: view.plant })} />
}

function LineView({ view, line, onLine }: { view: PlantView; line: string | null; onLine: (line: string) => void }) {
  const { t, metric } = useLabels()
  const theme = useTheme()
  const lines = view.lines!
  const ids = lines.summary.map((r) => String(r.Line_ID))
  const chosen = line && ids.includes(line) ? line : ids[0]
  const names = Object.fromEntries(lines.summary.map((r) => [String(r.Line_ID), String(r.Line_Name ?? '')]))
  const rows = lines.weekly.filter((r) => String(r.Line_ID) === chosen)
  const option = useMemo(() => ({
    color: [theme.palette.primary.main, theme.palette.warning.main, theme.palette.text.secondary], legend: { bottom: 0 }, grid: { left: 8, right: 16, top: 30, bottom: 40, containLabel: true },
    tooltip: { trigger: 'axis', valueFormatter: (v: number) => (v === null ? '—' : v.toFixed(1)) },
    xAxis: { type: 'category', name: t('shell.unit.week'), nameLocation: 'middle', nameGap: 26, data: rows.map((r) => shortWeek(String(r.Order_Date))) },
    yAxis: { type: 'value', name: t('ent.lines.hours') },
    series: [
      { type: 'bar', stack: 'h', name: t('ent.lines.production'), data: rows.map((r) => r.Production_Hours) },
      { type: 'bar', stack: 'h', name: t('ent.lines.changeover'), data: rows.map((r) => r.Changeover_Hours) },
      { type: 'bar', stack: 'h', name: t('ent.lines.idle'), data: rows.map((r) => r.Idle_Hours),
        label: { show: true, position: 'top', color: theme.palette.error.main, formatter: (p: { dataIndex: number }) => (rows[p.dataIndex].Line_Constrained ? '▲' : '') } },
    ],
  }), [rows, t, theme])
  return (
    <Card title={t('ent.lines.title', { plant: view.plant })} caption={t('ent.lines.caption')} variant="outlined" sx={{ mb: 2 }}>
      <FormControl size="small" sx={{ mb: 2, minWidth: 280 }}>
        <InputLabel id="line-select">{t('ent.lines.select')}</InputLabel>
        <Select labelId="line-select" label={t('ent.lines.select')} value={chosen} onChange={(e) => onLine(String(e.target.value))}>
          {ids.map((id) => <MenuItem key={id} value={id}>{`${id} · ${names[id]}`}</MenuItem>)}
        </Select>
      </FormControl>
      <EChart option={option} height={280} ariaLabel={t('ent.lines.hours')} />
      <Typography variant="body2" color="text.secondary">{t('ent.lines.marker')}</Typography>
      <Accordion disableGutters variant="outlined" sx={{ mt: 1.5 }}>
        <AccordionSummary expandIcon={<ExpandMoreIcon />}>{t('plant.details')}</AccordionSummary>
        <AccordionDetails><DataTable rows={lines.summary} label={t('ent.lines.title', { plant: view.plant })}
          header={(c) => (c === 'Line_Name' ? t('ent.lines.select') : metric(c))} /></AccordionDetails>
      </Accordion>
    </Card>
  )
}

/** Plant bottlenecks tab (Streamlit _plant_bottlenecks): plant first, then lines, products and the hand-off. */
export default function PlantTab({ scenario, plants, plantTable, plant, line, product, week, onPlant, onLine, onProduct, onInvestigate, showDetails = true }: {
  scenario: string; plants: PlantCard[]; plantTable: Record<string, unknown>[]; plant: string | null; line: string | null
  product: string | null; week: string | null; onPlant: (p: string) => void; onLine: (l: string) => void; onProduct: (p: string) => void
  onInvestigate: (plant: string, product: string, week: string | null) => void
  showDetails?: boolean
}) {
  const { t } = useLabels()
  const ids = plants.map((p) => p.plant)
  const chosen = plant && ids.includes(plant) ? plant : ids[0] ?? null
  const view = usePlant(scenario, chosen)
  const data = view.data
  const productIds = data?.products.map((r) => String(r['Product Card Id'])) ?? []
  const pick = product && productIds.includes(product) ? product : productIds[0] ?? null
  const names = Object.fromEntries((data?.products ?? []).map((r) => [String(r['Product Card Id']), String(r['Product Name'])]))
  const marked = week ? data?.weekly.find((row) => String(row.Order_Date).startsWith(week)) : undefined
  if (!chosen) return null
  return (
    <>
      <Stack direction="row" spacing={0.5} sx={{ alignItems: 'center', mb: 1.5 }}>
        <InfoOutlinedIcon fontSize="small" color="action" />
        <Typography variant="body2" color="text.secondary">{t('plant.intro')}</Typography>
      </Stack>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 0.5 }}>{t('ui.planning_risk_summary.5b95e6edfd45')}</Typography>
      <Cards plants={plants} chosen={chosen} onPlant={onPlant} />
      {!data ? <Skeleton variant="rounded" height={300} /> : (
        <>
          <Card title={t('plant.weekly_title', { plant: data.plant })} variant="outlined" sx={{ mb: 2 }} data-view-focus>
            {marked && <Typography variant="body2" sx={{ fontWeight: 600, mb: 0.5 }}>
              {t('web.risks.marked_week', { week: String(marked.Order_Date), rate: formatRatio(marked.Capacity_Utilization as number) })}</Typography>}
            <UtilizationChart view={data} week={marked ? String(marked.Order_Date) : null} />
            <Typography variant="body2" color="text.secondary">
              {data.short.n ? t('plant.weekly_short', { short: data.short.n, weeks: data.short.weeks, first: data.short.first }) : t('plant.weekly_ok')}
            </Typography>
          </Card>
          {data.lines && (
            <>
              <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>{t('ent.lines.plant_note')}</Typography>
              <LineView view={data} line={line} onLine={onLine} />
            </>
          )}
          {data.products.length > 0 && pick && (
            <Card title={t('plant.products_title', { plant: data.plant })} caption={t('plant.products_caption')} variant="outlined" sx={{ mb: 2 }}>
              <DataTable rows={data.products} label={t('plant.products_title', { plant: data.plant })} />
              <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} sx={{ mt: 2, alignItems: { sm: 'center' } }}>
                <FormControl size="small" sx={{ minWidth: 280 }}>
                  <InputLabel id="plant-product">{t('plant.product_pick')}</InputLabel>
                  <Select labelId="plant-product" label={t('plant.product_pick')} value={pick} onChange={(e) => onProduct(String(e.target.value))}>
                    {productIds.map((id) => <MenuItem key={id} value={id}>{`${names[id]} (${id})`}</MenuItem>)}
                  </Select>
                </FormControl>
                <Tooltip describeChild title={t('risk.investigate_plant_help')}>
                  <Button variant="contained" endIcon={<ArrowForwardIcon />}
                    onClick={() => onInvestigate(data.plant, pick, data.first_problem_weeks[pick] ?? null)}>{t('plant.view_root_cause')}</Button>
                </Tooltip>
              </Stack>
            </Card>
          )}
          {showDetails && <Accordion disableGutters variant="outlined">
            <AccordionSummary expandIcon={<ExpandMoreIcon />}><TableChartIcon fontSize="small" sx={{ mr: 1 }} />{t('plant.details')}</AccordionSummary>
            <AccordionDetails>
              <DataTable rows={plantTable as never} label={t('plant.details')} />
              <Box sx={{ mt: 2 }}><DataTable rows={data.weekly} label={t('plant.weekly_title', { plant: data.plant })} /></Box>
              <Typography sx={{ mt: 2, mb: 1, fontWeight: 600 }}>{t('ui.planning_risk_summary.a394e9e5b9c1').replaceAll('**', '')}</Typography>
              <DataTable rows={data.contributors} label={t('ui.planning_risk_summary.a394e9e5b9c1').replaceAll('**', '')} />
            </AccordionDetails>
          </Accordion>}
        </>
      )}
    </>
  )
}
