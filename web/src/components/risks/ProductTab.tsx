import ArrowForwardIcon from '@mui/icons-material/ArrowForward'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import { Accordion, AccordionDetails, AccordionSummary, Alert, Autocomplete, Box, Button, Checkbox, Chip,
  FormControlLabel, Grid, Stack, TextField, ToggleButton, ToggleButtonGroup, Typography } from '@mui/material'
import { useTheme } from '@mui/material/styles'
import { useMemo, useState, type ReactNode } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { useProduct, type ProductView, type RisksView, type InvestigationEntry } from '../../api/pages'
import type { Row } from '../../api/plan'
import { formatQuantity, formatRatio, shortWeek } from '../../lib/format'
import { useLabels } from '../../lib/labels'
import { translateRisk } from '../../lib/riskText'
import { withReturn } from '../../lib/contextLinks'
import EChart from '../charts/EChart'
import DataTable from '../DataTable'
import MetricHelp from '../MetricHelp'
import { MetricCard } from './shared'

const SERIES = [
  ['Scenario_Qualified_Demand', 'risk.product.series.demand'],
  ['Internal_Production_Qty', 'risk.product.series.production'],
  ['Ending_Inventory', 'risk.product.series.inventory'],
  ['Ending_Backlog', 'risk.product.series.backlog'],
] as const
type SeriesKey = (typeof SERIES)[number][0]
const PRIMARY_CARDS = ['Demand_Fulfillment_Rate', 'Production_Coverage_Rate', 'Ending_Inventory', 'Ending_Backlog']

/** Use the engine's ending backlog directly: later fulfillment can reduce it. */
function productWeeklyForecast(data: ProductView) {
  const unfulfilled = new Map<string, number>()
  for (const row of data.weekly_table) {
    const date = String(row.Order_Date)
    unfulfilled.set(date, (unfulfilled.get(date) ?? 0) + Number(row.Current_Unfulfilled_Qty ?? 0))
  }
  return data.series.map((row, index) => ({ week: `W${index + 1}`, date: String(row.Order_Date),
    current: unfulfilled.get(String(row.Order_Date)) ?? 0, backlog: Number(row.Ending_Backlog ?? 0) }))
}

function Forecast({ data }: { data: ProductView }) {
  const { t } = useLabels()
  const [mode, setMode] = useState<'current' | 'backlog'>('current')
  const weeks = useMemo(() => productWeeklyForecast(data), [data])
  return <Box component="section" aria-labelledby="risk-forecast" sx={{ mt: 4 }}>
    <Stack direction={{ xs: 'column', sm: 'row' }} sx={{ mb: 1.5, gap: 1.5, alignItems: { sm: 'center' }, justifyContent: 'space-between' }}>
      <Box><Typography id="risk-forecast" component="h2" sx={{ fontSize: '1.15rem', fontWeight: 650 }}>{t('web.risks.forecast_title')}</Typography>
        <Typography variant="body2" color="text.secondary">{t('web.risks.forecast_subtitle', { name: data.name })}</Typography></Box>
      <ToggleButtonGroup exclusive size="small" value={mode} onChange={(_, value) => { if (value) setMode(value) }} aria-label={t('web.risks.forecast_mode')}>
        <ToggleButton value="current">{t('web.risks.current_unfulfilled')}</ToggleButton>
        <ToggleButton value="backlog">{t('web.risks.cumulative_backlog')}</ToggleButton>
      </ToggleButtonGroup>
    </Stack>
    {weeks.length === 0 ? <Alert severity="info">{t('web.risks.no_weekly_data')}</Alert> :
      <Box sx={{ overflowX: 'auto', borderTop: 1, borderBottom: 1, borderColor: 'divider' }}>
        <Box component="table" aria-label={t('web.risks.forecast_title')} sx={{ borderCollapse: 'collapse', minWidth: '100%', whiteSpace: 'nowrap',
          '& th, & td': { px: 1.5, py: 1.25, textAlign: 'right', borderBottom: 1, borderColor: 'divider' },
          '& th:first-of-type, & td:first-of-type': { position: 'sticky', left: 0, bgcolor: 'background.default', textAlign: 'left', zIndex: 1 } }}>
          <Box component="thead"><Box component="tr"><Box component="th" scope="col">{t('shell.unit.week')}</Box>
            {weeks.map((week) => <Box component="th" key={week.date} scope="col" title={week.date}>{week.week}</Box>)}</Box></Box>
          <Box component="tbody"><Box component="tr"><Box component="th" scope="row">{mode === 'current' ? t('web.risks.current_unfulfilled') : t('web.risks.cumulative_backlog')}</Box>
            {weeks.map((week) => <Box component="td" key={week.date} title={week.date}>{formatQuantity(week[mode])}</Box>)}</Box></Box>
        </Box>
      </Box>}
    <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1 }}>{t('web.risks.forecast_note')}
      <MetricHelp helpKey={mode === 'current' ? 'web.ia.help.weekly_unmet' : 'web.ia.help.cumulative_backlog'} /></Typography>
  </Box>
}

function Trend({ data }: { data: ProductView }) {
  const { t } = useLabels()
  const theme = useTheme()
  const [selected, setSelected] = useState<SeriesKey[]>(['Scenario_Qualified_Demand'])
  const secondary = selected.some((key) => key === 'Ending_Backlog' || key === 'Ending_Inventory')
  const flow = selected.some((key) => key === 'Scenario_Qualified_Demand' || key === 'Internal_Production_Qty')
  const option = useMemo(() => ({
    legend: { bottom: 0 }, grid: { left: 12, right: secondary ? 52 : 16, top: 28, bottom: 42, containLabel: true },
    tooltip: { trigger: 'axis', valueFormatter: (value: number) => formatQuantity(value) },
    xAxis: { type: 'category', name: t('shell.unit.week'), nameLocation: 'middle', nameGap: 26,
      data: data.series.map((row) => shortWeek(String(row.Order_Date))) },
    yAxis: [{ type: 'value', name: t('web.risks.flow_axis'), show: flow },
      { type: 'value', name: t('web.risks.balance_axis'), show: secondary }],
    series: SERIES.filter(([key]) => selected.includes(key)).map(([key, label]) => ({ type: 'line', name: t(label), symbolSize: 5,
      yAxisIndex: key === 'Ending_Backlog' || key === 'Ending_Inventory' ? 1 : 0,
      itemStyle: { color: key === 'Scenario_Qualified_Demand' ? theme.palette.primary.main : key === 'Internal_Production_Qty'
        ? theme.palette.success.main : key === 'Ending_Inventory' ? theme.palette.info.main : theme.palette.warning.main },
      data: data.series.map((row) => row[key]) })),
  }), [data, selected, secondary, flow, t, theme])
  return <Box component="section" aria-labelledby="risk-trend" sx={{ mt: 4 }}>
    <Typography id="risk-trend" component="h2" sx={{ fontSize: '1.15rem', fontWeight: 650, mb: 1 }}>{t('risk.product.weekly_title')}</Typography>
    <Stack direction="row" sx={{ mb: 1, flexWrap: 'wrap' }}>
      {SERIES.map(([key, label]) => <FormControlLabel key={key} label={t(label)} sx={{ mr: 2 }}
        control={<Checkbox size="small" checked={selected.includes(key)} onChange={(_, checked) => setSelected((old) =>
          checked ? [...old, key] : old.filter((item) => item !== key))} />} />)}
    </Stack>
    {selected.length === 0 ? <Alert severity="info">{t('web.risks.select_metric')}</Alert>
      : <EChart option={option} height={290} ariaLabel={t('risk.product.weekly_title')} />}
    <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
      {data.problem ? t('risk.product.problem_weeks', data.problem) : t('risk.product.no_problem_weeks')}
    </Typography>
  </Box>
}

function ProductDashboard({ data, riskRow, scenario, investigationUrl, showTrend, showDetails }: {
  data: ProductView; riskRow: Row | undefined; scenario: string; investigationUrl: (entry: InvestigationEntry) => string
  showTrend: boolean; showDetails: boolean
}) {
  const { t, zh, localize, scenario: scenarioLabel } = useLabels()
  const location = useLocation()
  const from = `${location.pathname}${location.search}`
  const statusColor = data.category === 'At Risk' ? 'error' : data.category === 'Watch' ? 'warning' : 'success'
  const plant = String(riskRow?.Plants ?? '').split(',')[0]?.trim()
  // The resolver chooses the affected plant for this product and week.
  const causeUrl = investigationUrl({ product: data.product_id, week: data.first_problem_week })
  return <Box key={data.product_id}>
    <Box data-view-focus>
    <Stack direction={{ xs: 'column', sm: 'row' }} sx={{ mb: 2, gap: 1, alignItems: { xs: 'flex-start', sm: 'center' } }}>
      <Typography component="h2" sx={{ fontSize: '1.3rem', fontWeight: 650 }}>{data.name}</Typography>
      <Typography variant="body2" color="text.secondary">{data.product_id}</Typography>
      <Chip size="small" color={statusColor} variant="outlined" label={localize(data.category)} />
    </Stack>
    <Grid container spacing={1.5} sx={{ borderTop: 1, borderBottom: 1, borderColor: 'divider' }}>
      {data.cards.filter((card) => PRIMARY_CARDS.includes(card.metric)).map((card) => <Grid key={card.metric} size={{ xs: 6, md: 3 }}><MetricCard {...card} /></Grid>)}
    </Grid>
    </Box>
    <Box component="section" aria-labelledby="risk-evidence" sx={{ mt: 3, maxWidth: 950 }}>
      <Typography id="risk-evidence" component="h2" sx={{ fontSize: '1.15rem', fontWeight: 650, mb: 1 }}>{t('web.risks.evidence_title')}</Typography>
      <Typography variant="body2" color="text.secondary">{translateRisk(data.reason, t, zh) || t('web.risks.no_cause')}</Typography>
      <Stack direction="row" sx={{ mt: 1.5, gap: 1, flexWrap: 'wrap' }}>
        <Button size="small" component={Link} to={withReturn(causeUrl, from)} endIcon={<ArrowForwardIcon />}>{t('nav.root_cause_investigation')}</Button>
        <Button size="small" component={Link} to={withReturn(`/capacity?scenario=${encodeURIComponent(scenario)}${plant ? `&plant=${encodeURIComponent(plant)}` : ''}`, from)}>{t('web.workspace.capacity')}</Button>
        <Button size="small" component={Link} to={withReturn(`/scenarios?scenario=${encodeURIComponent(scenario)}&view=risk`, from)}>{t('nav.scenario_risk')}</Button>
      </Stack>
    </Box>
    <Forecast data={data} />
    {showTrend && <Trend data={data} />}
    {showDetails && <Accordion disableGutters variant="outlined" sx={{ mt: 3 }}>
      <AccordionSummary expandIcon={<ExpandMoreIcon />}>{t('web.risks.detail_title')}</AccordionSummary>
      <AccordionDetails>
        <DataTable rows={data.weekly_table} label={t('risk.product.weekly_table')} />
        {data.scenarios && <Box sx={{ mt: 2 }}><Typography component="h3" sx={{ fontWeight: 650, mb: 1 }}>{t('risk.product.scenarios_title')}</Typography>
          <DataTable rows={data.scenarios} label={t('risk.product.scenarios_title')}
            render={{ Scenario: (value) => scenarioLabel(String(value)), Risk_Category: (value) => localize(value),
              Risk_Reason: (value) => translateRisk(value, t, zh) }} /></Box>}
        {data.cards.filter((card) => !PRIMARY_CARDS.includes(card.metric)).map((card) => <MetricCard key={card.metric} {...card} />)}
      </AccordionDetails>
    </Accordion>}
  </Box>
}

/** Overall counts and exactly one selected product's monitoring data. */
export default function ProductTab({ view, product, onProduct, investigationUrl, settings, showTrend = true, showDetails = true }: {
  view: RisksView; product: string | null; onProduct: (id: string) => void
  investigationUrl: (entry: InvestigationEntry) => string; settings: ReactNode; showTrend?: boolean; showDetails?: boolean
}) {
  const { t } = useLabels()
  const options = view.products.map((row) => ({ id: String(row['Product Card Id']), name: String(row.Product_Name), row }))
  const selected = options.find((option) => option.id === product) ?? options[0] ?? null
  const detail = useProduct(view.scenario, selected?.id ?? null)
  const atRisk = view.products.filter((row) => row.Risk_Category === 'At Risk').length
  const total = view.products.length
  return <>
    <Box component="section" aria-label={t('web.risks.scope_title')} sx={{ display: 'flex', flexWrap: 'wrap', columnGap: { xs: 3, md: 7 }, rowGap: 1,
      borderBottom: 1, borderColor: 'divider', pb: 2, mb: 3 }}>
      <Box><Typography variant="caption" color="text.secondary">{t('web.risks.at_risk_count')}</Typography>
        <Typography sx={{ fontSize: '1.55rem', fontWeight: 650 }}>{formatQuantity(atRisk)}</Typography></Box>
      <Box><Typography variant="caption" color="text.secondary">{t('web.risks.total_products')}</Typography>
        <Typography sx={{ fontSize: '1.55rem', fontWeight: 650 }}>{formatQuantity(total)}</Typography></Box>
      <Box><Typography variant="caption" color="text.secondary">{t('web.risks.risk_share')}</Typography>
        <Typography sx={{ fontSize: '1.55rem', fontWeight: 650 }}>{total ? formatRatio(atRisk / total) : '—'}</Typography></Box>
    </Box>
    {settings}
    {selected ? <>
      <Typography component="h2" sx={{ fontSize: '1.15rem', fontWeight: 650, mb: 1 }}>{t('web.risks.product_section')}</Typography>
      <Autocomplete options={options} value={selected} onChange={(_, option) => { if (option) onProduct(option.id) }}
        getOptionLabel={(option) => `${option.name} (${option.id})`}
        isOptionEqualToValue={(option, value) => option.id === value.id}
        sx={{ maxWidth: 440, mb: 2 }} size="small"
        renderInput={(params) => <TextField {...params} label={t('web.risks.product_search')} />} />
      {detail.isError && <Alert severity="error">{t('web.plan.failed')}</Alert>}
      {detail.isLoading && <Typography color="text.secondary">{t('web.loading')}</Typography>}
      {detail.data && detail.data.product_id === selected.id && <ProductDashboard key={selected.id} data={detail.data}
        riskRow={selected.row} scenario={view.scenario} investigationUrl={investigationUrl}
        showTrend={showTrend} showDetails={showDetails} />}
    </> : <Alert severity="info">{t('web.risks.no_products')}</Alert>}
  </>
}
