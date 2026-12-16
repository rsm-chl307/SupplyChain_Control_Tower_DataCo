import ArrowForwardIcon from '@mui/icons-material/ArrowForward'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import InfoOutlinedIcon from '@mui/icons-material/InfoOutlined'
import TableChartIcon from '@mui/icons-material/TableChart'
import {
  Accordion, AccordionDetails, AccordionSummary, Box, Button, Chip, FormControl, Grid, InputLabel, MenuItem, Paper,
  Select, Skeleton, Stack, ToggleButton, ToggleButtonGroup, Tooltip, Typography,
} from '@mui/material'
import { useMemo } from 'react'
import { usePlant, type PlantCard, type PlantView } from '../../api/pages'
import { formatQuantity, formatRatio, shortWeek } from '../../lib/format'
import { useLabels } from '../../lib/labels'
import { unitText } from '../../lib/riskText'
import Card from '../Card'
import EChart from '../charts/EChart'
import DataTable from '../DataTable'

function Cards({ plants }: { plants: PlantCard[] }) {
  const { t } = useLabels()
  return (
    <Grid container spacing={1.5} sx={{ mb: 2 }}>
      {plants.map((p) => (
        <Grid key={p.plant} size={{ xs: 12, sm: 6, md: 3 }}>
          <Paper variant="outlined" sx={{ p: 1.5, height: '100%' }} data-testid={`plant-card-${p.plant}`}>
            <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
              <Typography sx={{ fontWeight: 600 }}>{p.plant}</Typography>
              <Chip size="small" color={p.short ? 'error' : 'success'} variant="outlined" label={p.short ? t('plant.card.short') : t('plant.card.ok')} />
            </Stack>
            <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>{t('plant.card.utilization')}</Typography>
            <Typography sx={{ fontSize: '1.5rem', fontWeight: 600 }}>{formatRatio(p.utilization)}</Typography>
            <Typography variant="body2" color="text.secondary">
              {t('plant.card.detail', { short: p.short, weeks: p.weeks, unmet: formatQuantity(p.unmet), unit: unitText(p.unit, t) })}
            </Typography>
          </Paper>
        </Grid>
      ))}
    </Grid>
  )
}

function UtilizationChart({ view }: { view: PlantView }) {
  const { t, metric } = useLabels()
  const option = useMemo(() => ({
    grid: { left: 8, right: 16, top: 30, bottom: 40, containLabel: true },
    legend: { bottom: 0, data: [t('plant.chart.short'), t('plant.chart.ok')] },
    tooltip: { trigger: 'axis', valueFormatter: (v: number) => formatRatio(v) },
    xAxis: { type: 'category', name: metric('Order_Date'), nameLocation: 'middle', nameGap: 26,
      data: view.weekly.map((r) => shortWeek(String(r.Order_Date))) },
    yAxis: { type: 'value', name: metric('Capacity_Utilization'), axisLabel: { formatter: (v: number) => `${Math.round(v * 100)}%` } },
    series: [
      { type: 'bar', stack: 'u', name: t('plant.chart.short'), itemStyle: { color: '#DC2626' },
        data: view.weekly.map((r) => (r.Short ? r.Capacity_Utilization : null)) },
      { type: 'bar', stack: 'u', name: t('plant.chart.ok'), itemStyle: { color: '#2f5bd3' },
        data: view.weekly.map((r) => (r.Short ? null : r.Capacity_Utilization)) },
    ],
  }), [view, t, metric])
  return <EChart option={option} height={260} ariaLabel={t('plant.weekly_title', { plant: view.plant })} />
}

function LineView({ view, line, onLine }: { view: PlantView; line: string | null; onLine: (line: string) => void }) {
  const { t, metric } = useLabels()
  const lines = view.lines!
  const ids = lines.summary.map((r) => String(r.Line_ID))
  const chosen = line && ids.includes(line) ? line : ids[0]
  const names = Object.fromEntries(lines.summary.map((r) => [String(r.Line_ID), String(r.Line_Name ?? '')]))
  const rows = lines.weekly.filter((r) => String(r.Line_ID) === chosen)
  const option = useMemo(() => ({
    color: ['#2F6BFF', '#F59E0B', '#D1D5DB'], legend: { bottom: 0 }, grid: { left: 8, right: 16, top: 30, bottom: 40, containLabel: true },
    tooltip: { trigger: 'axis', valueFormatter: (v: number) => (v === null ? '—' : v.toFixed(1)) },
    xAxis: { type: 'category', name: t('shell.unit.week'), nameLocation: 'middle', nameGap: 26, data: rows.map((r) => shortWeek(String(r.Order_Date))) },
    yAxis: { type: 'value', name: t('ent.lines.hours') },
    series: [
      { type: 'bar', stack: 'h', name: t('ent.lines.production'), data: rows.map((r) => r.Production_Hours) },
      { type: 'bar', stack: 'h', name: t('ent.lines.changeover'), data: rows.map((r) => r.Changeover_Hours) },
      { type: 'bar', stack: 'h', name: t('ent.lines.idle'), data: rows.map((r) => r.Idle_Hours),
        label: { show: true, position: 'top', color: '#DC2626', formatter: (p: { dataIndex: number }) => (rows[p.dataIndex].Line_Constrained ? '▲' : '') } },
    ],
  }), [rows, t])
  return (
    <Card title={t('ent.lines.title', { plant: view.plant })} caption={t('ent.lines.caption')} variant="outlined" sx={{ mb: 2 }}>
      <DataTable rows={lines.summary} label={t('ent.lines.title', { plant: view.plant })}
        header={(c) => (c === 'Line_Name' ? t('ent.lines.select') : metric(c))} />
      <FormControl size="small" sx={{ mt: 2, minWidth: 280 }}>
        <InputLabel id="line-select">{t('ent.lines.select')}</InputLabel>
        <Select labelId="line-select" label={t('ent.lines.select')} value={chosen} onChange={(e) => onLine(String(e.target.value))}>
          {ids.map((id) => <MenuItem key={id} value={id}>{`${id} · ${names[id]}`}</MenuItem>)}
        </Select>
      </FormControl>
      <EChart option={option} height={280} ariaLabel={t('ent.lines.hours')} />
      <Typography variant="body2" color="text.secondary">{t('ent.lines.marker')}</Typography>
    </Card>
  )
}

/** Plant bottlenecks tab (Streamlit _plant_bottlenecks): plant first, then lines, products and the hand-off. */
export default function PlantTab({ scenario, plants, plantTable, plant, line, product, onPlant, onLine, onProduct, onInvestigate }: {
  scenario: string; plants: PlantCard[]; plantTable: Record<string, unknown>[]; plant: string | null; line: string | null
  product: string | null; onPlant: (p: string) => void; onLine: (l: string) => void; onProduct: (p: string) => void
  onInvestigate: (plant: string, product: string, week: string | null) => void
}) {
  const { t } = useLabels()
  const ids = plants.map((p) => p.plant)
  const chosen = plant && ids.includes(plant) ? plant : ids[0] ?? null
  const view = usePlant(scenario, chosen)
  const data = view.data
  const productIds = data?.products.map((r) => String(r['Product Card Id'])) ?? []
  const pick = product && productIds.includes(product) ? product : productIds[0] ?? null
  const names = Object.fromEntries((data?.products ?? []).map((r) => [String(r['Product Card Id']), String(r['Product Name'])]))
  if (!chosen) return null
  return (
    <>
      <Stack direction="row" spacing={0.5} sx={{ alignItems: 'center', mb: 1.5 }}>
        <InfoOutlinedIcon fontSize="small" color="action" />
        <Typography variant="body2" color="text.secondary">{t('plant.intro')}</Typography>
      </Stack>
      <Cards plants={plants} />
      <Typography variant="body2" color="text.secondary" id="plant-pick" sx={{ mb: 0.5 }}>{t('ui.planning_risk_summary.5b95e6edfd45')}</Typography>
      <ToggleButtonGroup exclusive size="small" value={chosen} aria-labelledby="plant-pick" sx={{ mb: 2 }}
        onChange={(_, v: string | null) => v && onPlant(v)}>
        {ids.map((id) => <ToggleButton key={id} value={id} sx={{ px: 2 }}>{id}</ToggleButton>)}
      </ToggleButtonGroup>
      {!data ? <Skeleton variant="rounded" height={300} /> : (
        <>
          <Card title={t('plant.weekly_title', { plant: data.plant })} variant="outlined" sx={{ mb: 2 }}>
            <UtilizationChart view={data} />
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
          <Accordion disableGutters variant="outlined">
            <AccordionSummary expandIcon={<ExpandMoreIcon />}><TableChartIcon fontSize="small" sx={{ mr: 1 }} />{t('plant.details')}</AccordionSummary>
            <AccordionDetails>
              <DataTable rows={plantTable as never} label={t('plant.details')} />
              <Box sx={{ mt: 2 }}><DataTable rows={data.weekly} label={t('plant.weekly_title', { plant: data.plant })} /></Box>
              <Typography sx={{ mt: 2, mb: 1, fontWeight: 600 }}>{t('ui.planning_risk_summary.a394e9e5b9c1').replaceAll('**', '')}</Typography>
              <DataTable rows={data.contributors} label={t('ui.planning_risk_summary.a394e9e5b9c1').replaceAll('**', '')} />
            </AccordionDetails>
          </Accordion>
        </>
      )}
    </>
  )
}
