import ArrowForwardIcon from '@mui/icons-material/ArrowForward'
import { Alert, Box, Button, Chip, Grid, Link as MuiLink, Skeleton, Stack, Typography } from '@mui/material'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import { useOverview, type Overview, type PlanSummary } from '../api/plan'
import DataTable from '../components/DataTable'
import CapacityHeatmap from '../components/overview/CapacityHeatmap'
import ExplorationPanel from '../components/overview/ExplorationPanel'
import KpiTiles, { EnterpriseKpis } from '../components/overview/KpiTiles'
import MainCauses from '../components/overview/MainCauses'
import ScenarioStrip from '../components/overview/ScenarioStrip'
import WeeklyChart from '../components/overview/WeeklyChart'
import PageHeader from '../components/PageHeader'
import ScenarioSwitch from '../components/ScenarioSwitch'
import MetricHelp from '../components/MetricHelp'
import { InlineCustomizeView } from '../components/ViewPreferences'
import { useViewPreferences, type ViewSection } from '../lib/viewPreferences'
import { formatQuantity, formatRatio } from '../lib/format'
import { useLabels } from '../lib/labels'
import { useScenario } from '../lib/useScenario'
import { withReturn } from '../lib/contextLinks'

function ExecutiveSummary({ data, focus }: { data: Overview; focus: boolean }) {
  const { t, metric } = useLabels()
  const location = useLocation()
  const from = `${location.pathname}${location.search}`
  const scenario = encodeURIComponent(data.scenario)
  const values = [
    { id: 'fulfillment', label: metric('Demand_Fulfillment_Rate'), metric: 'Demand_Fulfillment_Rate', value: formatRatio(data.tiles.find((tile) => tile.metric === 'Demand_Fulfillment_Rate')?.value),
      to: `/scenarios?scenario=${scenario}` },
    { id: 'risk', label: t('web.overview.risk_products'), helpKey: 'web.ia.help.risk_products', value: formatQuantity(data.alert?.n ?? 0),
      to: `/risks?scenario=${scenario}` },
    { id: 'backlog', label: metric('Ending_Backlog'), metric: 'Ending_Backlog', value: formatQuantity(data.tiles.find((tile) => tile.metric === 'Ending_Backlog')?.value),
      to: `/risks?scenario=${scenario}` },
    { id: 'capacity', label: t('web.overview.bottleneck_weeks'), helpKey: 'web.ia.help.bottleneck_weeks', value: formatQuantity(data.bottleneck_weeks),
      to: `/capacity?scenario=${scenario}` },
  ]
  return <Box data-view-focus={focus ? '' : undefined} sx={{ borderTop: 1, borderBottom: 1, borderColor: 'divider', py: 2, mb: 3 }}>
    <Grid container columnSpacing={0} rowSpacing={{ xs: 1.5, md: 0 }}>
      {values.map((item, index) => <Grid key={item.id} size={{ xs: 6, md: 3 }}>
        <Box data-testid={`summary-${item.id}`}
          sx={{ display: 'block', height: '100%', px: { xs: 1.25, md: 2.5 }, py: 0.5, color: 'text.primary',
            borderLeft: { xs: index % 2 ? 1 : 0, md: index ? 1 : 0 }, borderColor: 'divider',
            '&:hover .metric-label': { color: 'primary.main' }, '&:focus-visible': { outline: '2px solid', outlineColor: 'primary.main' } }}>
          <Typography className="metric-label" variant="body2" color="text.secondary" sx={{ mb: 0.6 }}>{item.label}
            <MetricHelp metric={'metric' in item ? item.metric : undefined} helpKey={'helpKey' in item ? item.helpKey : undefined} /></Typography>
          <Typography component={Link} to={withReturn(item.to, from)} sx={{ display: 'inline-block', color: 'text.primary', textDecoration: 'none',
            fontSize: { xs: '1.45rem', md: '1.85rem' }, fontWeight: 650, lineHeight: 1.15, fontVariantNumeric: 'tabular-nums',
            '&:hover': { color: 'primary.main' }, '&:focus-visible': { outline: '2px solid', outlineColor: 'primary.main' } }}>{item.value}</Typography>
        </Box>
      </Grid>)}
    </Grid>
  </Box>
}

function PriorityAttention({ data }: { data: Overview }) {
  const { t, scenario, localize } = useLabels()
  const location = useLocation()
  const from = `${location.pathname}${location.search}`
  const alert = data.alert
  const lead = data.causes.lead
  const query = `scenario=${encodeURIComponent(data.scenario)}`
  const level = alert?.level ?? 'healthy'
  const headline = alert?.level === 'at_risk'
    ? t('shell.alert.at_risk', { scenario: scenario(data.scenario), n: alert.n, units: formatQuantity(alert.units) })
    : alert?.level === 'watch' ? t('shell.alert.watch', { scenario: scenario(data.scenario), n: alert.n })
      : t('shell.alert.healthy', { scenario: scenario(data.scenario) })
  return <Box sx={{ mb: 4 }}>
    <Typography component="h2" variant="h2" sx={{ mb: 1.5 }}>{t('web.overview.priority')}</Typography>
    <Box sx={{ borderLeft: 3, borderColor: level === 'at_risk' ? 'error.main' : level === 'watch' ? 'warning.main' : 'success.main', pl: 2, py: 0.25 }}>
      <Typography sx={{ fontSize: '1rem', fontWeight: 600, mb: 0.75 }}>{headline}</Typography>
      {lead && <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
        {t('web.overview.dominant_cause', { cause: t(`cause.${lead.cause}`), share: formatRatio(lead.share) })}
      </Typography>}
      <MuiLink component={Link} to={withReturn(`/risks?${query}`, from)} sx={{ fontSize: '.85rem' }}>{t('web.overview.inspect')} →</MuiLink>
    </Box>
    {data.top_risks.length > 0 && <Box sx={{ mt: 2, borderTop: 1, borderColor: 'divider' }}>
      {data.top_risks.slice(0, 2).map((risk) => <Box key={risk.product_id} sx={{ py: 1.2, borderBottom: 1, borderColor: 'divider', display: 'flex', alignItems: 'center', gap: 1.5, flexWrap: 'wrap' }}>
        <Chip size="small" variant="outlined" color={risk.category === 'At Risk' ? 'error' : 'warning'} label={localize(risk.category)} />
        <MuiLink component={Link} to={withReturn(`/risks?${query}&product=${encodeURIComponent(risk.product_id)}`, from)}
          sx={{ color: 'text.primary', fontWeight: 550, flex: 1, minWidth: 140 }}>{risk.name}</MuiLink>
        <Typography variant="body2" color="text.secondary">{t('shell.overview.risk_line', { rate: formatRatio(risk.rate), backlog: formatQuantity(risk.backlog) })}</Typography>
      </Box>)}
    </Box>}
  </Box>
}

/** Decision-oriented entry to the existing planning views. All values come from /api/plan/overview. */
const SECTIONS: readonly ViewSection[] = [
  { id: 'causePreview', label: 'web.ia.section.overview.cause_preview', defaultVisible: true },
  { id: 'capacityPreview', label: 'web.ia.section.overview.capacity_preview', defaultVisible: true },
  { id: 'scenarioPreview', label: 'web.ia.section.overview.scenario_preview', defaultVisible: true },
  { id: 'causeChart', label: 'web.ia.section.overview.cause_chart', defaultVisible: false },
  { id: 'capacityHeatmap', label: 'web.ia.section.overview.capacity_heatmap', defaultVisible: false },
  { id: 'scenarioChart', label: 'web.ia.section.overview.scenario_chart', defaultVisible: false },
  { id: 'serviceKpis', label: 'web.ia.section.overview.service_kpis', defaultVisible: false },
  { id: 'pressureKpis', label: 'web.ia.section.overview.pressure_kpis', defaultVisible: false },
  { id: 'enterpriseKpis', label: 'web.ia.section.overview.enterprise_kpis', defaultVisible: false },
  { id: 'weeklyChart', label: 'web.ia.section.overview.weekly_chart', defaultVisible: false },
  { id: 'capacityTable', label: 'web.ia.section.overview.capacity_table', defaultVisible: false },
]
export default function OverviewPage({ plan }: { plan: PlanSummary }) {
  const { t, code } = useLabels()
  const location = useLocation()
  const from = `${location.pathname}${location.search}`
  const scenarios = plan.scenarios ?? []
  const [scenario, setScenario] = useScenario(scenarios)
  const view = useOverview(scenario)
  const prefs = useViewPreferences('overview', SECTIONS)
  const [params] = useSearchParams()
  const showWeekly = params.get('show') === 'weekly'  // a link can ask for the chart without changing the saved view
  const data = view.data
  const query = `scenario=${encodeURIComponent(scenario ?? '')}`
  const previews: ('cause' | 'capacity' | 'scenario')[] = []
  if (prefs.visible('causePreview')) previews.push('cause')
  if (prefs.visible('capacityPreview')) previews.push('capacity')
  if (prefs.visible('scenarioPreview')) previews.push('scenario')
  const tileMetrics = [
    ...(prefs.visible('serviceKpis') ? ['Demand_Fulfillment_Rate', 'Production_Coverage_Rate'] : []),
    ...(prefs.visible('pressureKpis') ? ['Capacity_Utilization', 'Ending_Backlog', 'Lost_Sales_Qty'] : []),
  ]
  const hasOptionalAnalysis = tileMetrics.length > 0 || prefs.visible('causeChart') || prefs.visible('capacityHeatmap') || prefs.visible('scenarioChart') ||
    prefs.visible('enterpriseKpis') || (prefs.visible('weeklyChart') && !showWeekly) || prefs.visible('capacityTable')

  return <Box component="section" aria-labelledby="page-overview">
    <PageHeader id="page-overview" title={t('shell.overview.title')} subtitle={t('web.overview.subtitle')}
      aside={<Stack direction="row" sx={{ gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
        <ScenarioSwitch scenarios={scenarios} value={scenario} onChange={setScenario} />
      </Stack>} />
    <Stack direction="row" spacing={1} sx={{ alignItems: 'center', mb: 2.5 }}>
      <ChipSource dataMode={plan.data_mode} />
    </Stack>
    {view.isError && <Alert severity="error" sx={{ mb: 2 }}>{t('web.plan.failed')}</Alert>}
    {!data && !view.isError ? <Skeleton variant="rounded" height={420} /> : data ? <Box className="overview-data-enter">
      <ExecutiveSummary data={data} focus={!showWeekly} />
      {showWeekly && <Box data-view-focus><WeeklyChart weekly={data.weekly} /></Box>}
      <PriorityAttention data={data} />
      <InlineCustomizeView sections={SECTIONS} values={prefs.values} onChange={prefs.change} onReset={prefs.reset} />
      {previews.length > 0 && <ExplorationPanel data={data} onSelect={setScenario} sections={previews} />}
      <Box sx={{ borderTop: 1, borderColor: 'divider', pt: 2.5, mb: 3 }}>
        <Typography component="h2" variant="h2" sx={{ mb: 1 }}>{t('web.overview.next')}</Typography>
        <Stack direction="row" spacing={1} sx={{ flexWrap: 'wrap', rowGap: 0.5 }}>
        <Button component={Link} to={withReturn(`/risks?${query}`, from)} endIcon={<ArrowForwardIcon />}>{t('web.overview.next.risks')}</Button>
        {plan.has_materials && <Button component={Link} to={withReturn(`/materials?${query}`, from)} endIcon={<ArrowForwardIcon />}>{t('web.overview.next.materials')}</Button>}
        <Button component={Link} to={withReturn(`/thisweek?${query}`, from)} endIcon={<ArrowForwardIcon />}>{t('web.overview.next.actions')}</Button>
        </Stack>
      </Box>

      {hasOptionalAnalysis && <Box sx={{ borderTop: 1, borderColor: 'divider', pt: 2.5, mb: 3 }}>
        <Typography component="h2" variant="h2" sx={{ mb: 0.5 }}>{t('web.overview.analysis')}</Typography>
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 2 }}>
          {t('shell.run.caption', { run: plan.run_id, mode: code(plan.data_mode ?? 'reference input') })}
        </Typography>
        {prefs.visible('causeChart') && <MainCauses causes={data.causes} scenario={data.scenario} />}
        {prefs.visible('capacityHeatmap') && <CapacityHeatmap data={data} />}
        {prefs.visible('scenarioChart') && <ScenarioStrip data={data} onSelect={setScenario} />}
        {tileMetrics.length > 0 && <KpiTiles data={data} metrics={tileMetrics} />}
        {prefs.visible('enterpriseKpis') && (data.enterprise_kpis
          ? <EnterpriseKpis kpis={data.enterprise_kpis} />
          : <Alert severity="info" sx={{ mb: 2 }}>{t('web.overview.enterprise_unavailable')}</Alert>)}
        {prefs.visible('weeklyChart') && !showWeekly && <WeeklyChart weekly={data.weekly} />}
        {prefs.visible('capacityTable') && <Box sx={{ mb: 2 }}>
          <Typography component="h3" variant="h4" sx={{ mb: 1 }}>{t('shell.overview.capacity_table')}</Typography>
          <DataTable rows={data.pools} label={t('shell.overview.capacity_table')} />
        </Box>}
      </Box>}
    </Box> : null}
  </Box>
}

function ChipSource({ dataMode }: { dataMode?: string }) {
  const { t } = useLabels()
  return <Typography component="span" variant="caption" sx={{ color: 'text.secondary', border: 1, borderColor: 'divider', px: 1, py: 0.5, borderRadius: 1, whiteSpace: 'nowrap' }}>
    {dataMode === 'SYNTHETIC_DEMO' ? t('web.workspace.status.demo') : dataMode === 'USER_DATA' ? t('web.workspace.status.uploaded') : t('web.workspace.status.loaded')}
  </Typography>
}
