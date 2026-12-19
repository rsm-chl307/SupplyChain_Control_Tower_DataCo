import ArrowForwardIcon from '@mui/icons-material/ArrowForward'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import { Accordion, AccordionDetails, AccordionSummary, Alert, Box, Button, Chip, Grid, Link as MuiLink, Skeleton, Stack, Typography } from '@mui/material'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useOverview, type Overview, type PlanSummary } from '../api/plan'
import CopilotPanel from '../components/copilot/CopilotPanel'
import DataTable from '../components/DataTable'
import ExplorationPanel from '../components/overview/ExplorationPanel'
import FirstUseTour from '../components/overview/FirstUseTour'
import { TOUR_EVENT, TOUR_KEY, TOUR_OPEN_KEY } from '../components/overview/tour'
import KpiTiles, { EnterpriseKpis } from '../components/overview/KpiTiles'
import WeeklyChart from '../components/overview/WeeklyChart'
import PageHeader from '../components/PageHeader'
import ScenarioSwitch from '../components/ScenarioSwitch'
import { formatQuantity, formatRatio } from '../lib/format'
import { useLabels } from '../lib/labels'
import { useScenario } from '../lib/useScenario'

function ExecutiveSummary({ data }: { data: Overview }) {
  const { t, metric } = useLabels()
  const scenario = encodeURIComponent(data.scenario)
  const values = [
    { id: 'fulfillment', label: metric('Demand_Fulfillment_Rate'), value: formatRatio(data.tiles.find((tile) => tile.metric === 'Demand_Fulfillment_Rate')?.value),
      to: `/scenarios?scenario=${scenario}` },
    { id: 'risk', label: t('web.overview.risk_products'), value: formatQuantity(data.alert?.n ?? 0),
      to: `/risks?scenario=${scenario}` },
    { id: 'backlog', label: metric('Ending_Backlog'), value: formatQuantity(data.tiles.find((tile) => tile.metric === 'Ending_Backlog')?.value),
      to: `/risks?scenario=${scenario}` },
    { id: 'capacity', label: t('web.overview.bottleneck_weeks'), value: formatQuantity(data.bottleneck_weeks),
      to: `/capacity?scenario=${scenario}` },
  ]
  return <Box sx={{ borderTop: 1, borderBottom: 1, borderColor: 'divider', py: 2, mb: 3 }}>
    <Grid container columnSpacing={0} rowSpacing={{ xs: 1.5, md: 0 }}>
      {values.map((item, index) => <Grid key={item.id} size={{ xs: 6, md: 3 }}>
        <Box component={Link} to={item.to} data-testid={`summary-${item.id}`}
          sx={{ display: 'block', height: '100%', px: { xs: 1.25, md: 2.5 }, py: 0.5, color: 'text.primary', textDecoration: 'none',
            borderLeft: { xs: index % 2 ? 1 : 0, md: index ? 1 : 0 }, borderColor: 'divider',
            '&:hover .metric-label': { color: 'primary.main' }, '&:focus-visible': { outline: '2px solid', outlineColor: 'primary.main' } }}>
          <Typography className="metric-label" variant="body2" color="text.secondary" sx={{ mb: 0.6 }}>{item.label}</Typography>
          <Typography sx={{ fontSize: { xs: '1.45rem', md: '1.85rem' }, fontWeight: 650, lineHeight: 1.15, fontVariantNumeric: 'tabular-nums' }}>{item.value}</Typography>
        </Box>
      </Grid>)}
    </Grid>
  </Box>
}

function PriorityAttention({ data }: { data: Overview }) {
  const { t, scenario, localize } = useLabels()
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
      <MuiLink component={Link} to={`/risks?${query}`} sx={{ fontSize: '.85rem' }}>{t('web.overview.inspect')} →</MuiLink>
    </Box>
    {data.top_risks.length > 0 && <Box sx={{ mt: 2, borderTop: 1, borderColor: 'divider' }}>
      {data.top_risks.slice(0, 2).map((risk) => <Box key={risk.product_id} sx={{ py: 1.2, borderBottom: 1, borderColor: 'divider', display: 'flex', alignItems: 'center', gap: 1.5, flexWrap: 'wrap' }}>
        <Chip size="small" variant="outlined" color={risk.category === 'At Risk' ? 'error' : 'warning'} label={localize(risk.category)} />
        <MuiLink component={Link} to={`/risks?${query}&product=${encodeURIComponent(risk.product_id)}`}
          sx={{ color: 'text.primary', fontWeight: 550, flex: 1, minWidth: 140 }}>{risk.name}</MuiLink>
        <Typography variant="body2" color="text.secondary">{t('shell.overview.risk_line', { rate: formatRatio(risk.rate), backlog: formatQuantity(risk.backlog) })}</Typography>
      </Box>)}
    </Box>}
  </Box>
}

/** Decision-oriented entry to the existing planning views. All values come from /api/plan/overview. */
export default function OverviewPage({ plan }: { plan: PlanSummary }) {
  const { t, code } = useLabels()
  const scenarios = plan.scenarios ?? []
  const [scenario, setScenario] = useScenario(scenarios)
  const view = useOverview(scenario)
  const [copilotOpen, setCopilotOpen] = useState(false)
  const [guideOpen, setGuideOpen] = useState(() => sessionStorage.getItem(TOUR_OPEN_KEY) === '1')
  const [tourAvailable, setTourAvailable] = useState(() => sessionStorage.getItem(TOUR_KEY) !== '1')
  useEffect(() => {
    sessionStorage.removeItem(TOUR_OPEN_KEY)
    const reopen = () => { sessionStorage.removeItem(TOUR_OPEN_KEY); setTourAvailable(true); setGuideOpen(true) }
    window.addEventListener(TOUR_EVENT, reopen)
    return () => window.removeEventListener(TOUR_EVENT, reopen)
  }, [])
  const data = view.data
  const query = `scenario=${encodeURIComponent(scenario ?? '')}`

  return <Box component="section" aria-labelledby="page-overview">
    <PageHeader id="page-overview" title={t('shell.overview.title')} subtitle={t('web.overview.subtitle')}
      aside={<ScenarioSwitch scenarios={scenarios} value={scenario} onChange={setScenario} />} />
    <Stack direction="row" spacing={1} sx={{ alignItems: 'center', mb: 2.5 }}>
      <ChipSource dataMode={plan.data_mode} />
    </Stack>
    {view.isError && <Alert severity="error" sx={{ mb: 2 }}>{t('web.plan.failed')}</Alert>}
    {!data && !view.isError ? <Skeleton variant="rounded" height={420} /> : data ? <Box className="overview-data-enter">
      <ExecutiveSummary data={data} />
      <PriorityAttention data={data} />
      <ExplorationPanel data={data} onSelect={setScenario} />
      <Box sx={{ borderTop: 1, borderColor: 'divider', pt: 2.5, mb: 3 }}>
        <Typography component="h2" variant="h2" sx={{ mb: 1 }}>{t('web.overview.next')}</Typography>
        <Stack direction="row" spacing={1} sx={{ flexWrap: 'wrap', rowGap: 0.5 }}>
        <Button component={Link} to={`/risks?${query}`} endIcon={<ArrowForwardIcon />}>{t('web.overview.next.risks')}</Button>
        {plan.has_materials && <Button component={Link} to={`/materials?${query}`} endIcon={<ArrowForwardIcon />}>{t('web.overview.next.materials')}</Button>}
        <Button component={Link} to={`/thisweek?${query}`} endIcon={<ArrowForwardIcon />}>{t('web.overview.next.actions')}</Button>
        </Stack>
      </Box>

      <Accordion disableGutters variant="outlined" sx={{ mb: 1.5 }}>
        <AccordionSummary expandIcon={<ExpandMoreIcon />}><Typography component="h2" variant="h4">{t('web.overview.details')}</Typography></AccordionSummary>
        <AccordionDetails>
          <Typography variant="caption" color="text.secondary">{t('shell.run.caption', { run: plan.run_id, mode: code(plan.data_mode ?? 'reference input') })}</Typography>
          <KpiTiles data={data} />
          {data.enterprise_kpis && <EnterpriseKpis kpis={data.enterprise_kpis} />}
          <WeeklyChart weekly={data.weekly} />
          <Accordion disableGutters variant="outlined"><AccordionSummary expandIcon={<ExpandMoreIcon />}>{t('shell.overview.capacity_table')}</AccordionSummary>
            <AccordionDetails><DataTable rows={data.pools} label={t('shell.overview.capacity_table')} /></AccordionDetails></Accordion>
        </AccordionDetails>
      </Accordion>
      {tourAvailable && <Accordion disableGutters variant="outlined" expanded={guideOpen} onChange={(_, open) => setGuideOpen(open)} sx={{ mb: 1.5 }}>
        <AccordionSummary expandIcon={<ExpandMoreIcon />}>{t('tour.title')}</AccordionSummary>
        <AccordionDetails><FirstUseTour onClose={() => { setGuideOpen(false); setTourAvailable(false) }} /></AccordionDetails>
      </Accordion>}
      <Accordion disableGutters variant="outlined" expanded={copilotOpen} onChange={(_, open) => setCopilotOpen(open)} sx={{ mb: 3 }}>
        <AccordionSummary expandIcon={<ExpandMoreIcon />}><Typography component="h2" variant="h4">{t('web.copilot.title')} · {t('web.overview.preview')}</Typography></AccordionSummary>
        <AccordionDetails>{copilotOpen && scenario && <CopilotPanel scenario={scenario} />}</AccordionDetails>
      </Accordion>
    </Box> : null}
  </Box>
}

function ChipSource({ dataMode }: { dataMode?: string }) {
  const { t } = useLabels()
  return <Typography component="span" variant="caption" sx={{ color: 'text.secondary', border: 1, borderColor: 'divider', px: 1, py: 0.5, borderRadius: 1, whiteSpace: 'nowrap' }}>
    {dataMode === 'SYNTHETIC_DEMO' ? t('web.workspace.status.demo') : dataMode === 'USER_DATA' ? t('web.workspace.status.uploaded') : t('web.workspace.status.loaded')}
  </Typography>
}
