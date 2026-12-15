import TableChartIcon from '@mui/icons-material/TableChart'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import { Accordion, AccordionDetails, AccordionSummary, Alert, Box, Grid, Skeleton, Stack, Typography } from '@mui/material'
import { useOverview, type PlanSummary } from '../api/plan'
import CopilotPanel from '../components/copilot/CopilotPanel'
import DataTable from '../components/DataTable'
import LivePanel from '../components/LivePanel'
import CapacityHeatmap from '../components/overview/CapacityHeatmap'
import FirstUseTour from '../components/overview/FirstUseTour'
import KpiTiles, { EnterpriseKpis } from '../components/overview/KpiTiles'
import MainCauses from '../components/overview/MainCauses'
import RiskAlert from '../components/overview/RiskAlert'
import ScenarioStrip from '../components/overview/ScenarioStrip'
import TopRisks from '../components/overview/TopRisks'
import WeeklyChart from '../components/overview/WeeklyChart'
import ScenarioSwitch from '../components/ScenarioSwitch'
import { useScenario } from '../lib/useScenario'
import { useLabels } from '../lib/labels'

/** Overview page (Streamlit _overview_page); the Copilot is part of the page, below the plan. */
export default function OverviewPage({ plan }: { plan: PlanSummary }) {
  const { t, code } = useLabels()
  const scenarios = plan.scenarios ?? []
  const [scenario, setScenario] = useScenario(scenarios)
  const view = useOverview(scenario)
  const data = view.data

  return (
    <Box component="section" aria-labelledby="page-overview">
      {plan.live && <LivePanel key={JSON.stringify(plan.live)} settings={plan.live} />}
      <Typography id="page-overview" variant="h1" sx={{ mb: 0.5 }}>{t('shell.overview.title')}</Typography>
      <Typography color="text.secondary" sx={{ mb: 2 }}>{t('shell.run.caption', { run: plan.run_id, mode: code(plan.data_mode ?? 'reference input') })}</Typography>
      <FirstUseTour />
      <Stack sx={{ mb: 2 }}><ScenarioSwitch scenarios={scenarios} value={scenario} onChange={setScenario} /></Stack>
      {view.isError && <Alert severity="error">{t('web.plan.failed')}</Alert>}
      {!data ? <Skeleton variant="rounded" height={420} /> : (
        <>
          <RiskAlert data={data} />
          <MainCauses causes={data.causes} scenario={scenario} />
          <KpiTiles data={data} />
          {data.enterprise_kpis && <EnterpriseKpis kpis={data.enterprise_kpis} />}
          <Grid container spacing={2} sx={{ mb: 2 }}>
            <Grid size={{ xs: 12, md: 8 }}><CapacityHeatmap data={data} /></Grid>
            <Grid size={{ xs: 12, md: 4 }}><TopRisks data={data} /></Grid>
          </Grid>
          <ScenarioStrip data={data} onSelect={setScenario} />
          <WeeklyChart weekly={data.weekly} />
          <Accordion disableGutters variant="outlined" sx={{ mb: 1 }}>
            <AccordionSummary expandIcon={<ExpandMoreIcon />}><TableChartIcon fontSize="small" sx={{ mr: 1 }} />{t('shell.overview.capacity_table')}</AccordionSummary>
            <AccordionDetails><DataTable rows={data.pools} label={t('shell.overview.capacity_table')} /></AccordionDetails>
          </Accordion>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>{t('ui.sequential_views.1414d57755db')}</Typography>
        </>
      )}
      {scenario && <CopilotPanel scenario={scenario} />}
    </Box>
  )
}
