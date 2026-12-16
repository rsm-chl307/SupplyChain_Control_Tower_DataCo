import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import TableChartIcon from '@mui/icons-material/TableChart'
import { Accordion, AccordionDetails, AccordionSummary, Alert, Box, Grid, Skeleton, Typography } from '@mui/material'
import { useMemo } from 'react'
import { useScenarios, type PlanSummary, type Row, type ScenariosView } from '../api/plan'
import Card from '../components/Card'
import EChart from '../components/charts/EChart'
import DataTable from '../components/DataTable'
import LivePanel from '../components/LivePanel'
import Countermeasures from '../components/scenarios/Countermeasures'
import Tradeoff from '../components/scenarios/Tradeoff'
import { formatPoints, formatQuantity, formatRatio, formatSignedQuantity } from '../lib/format'
import { isRatio, useLabels } from '../lib/labels'

function ScenarioBar({ rows, column, ratio, title }: { rows: Row[]; column: string; ratio: boolean; title: string }) {
  const { scenario } = useLabels()
  const option = useMemo(() => ({
    title: { text: title, left: 0, textStyle: { fontSize: 13, fontWeight: 600 } },
    grid: { left: 8, right: 24, top: 32, bottom: 8, containLabel: true },
    xAxis: { type: 'value', axisLabel: { formatter: (v: number) => (ratio ? `${Math.round(v * 100)}%` : formatQuantity(v)) } },
    yAxis: { type: 'category', inverse: true, data: rows.map((r) => scenario(String(r.Scenario))) },
    tooltip: { trigger: 'item', valueFormatter: (v: number) => (ratio ? formatRatio(v) : formatQuantity(v)) },
    series: [{ type: 'bar', barWidth: 18, data: rows.map((r) => ({ value: r[column],
      itemStyle: { color: r.Scenario === 'Baseline' ? '#9aa3b2' : '#2f5bd3', borderRadius: [0, 3, 3, 0] } })) }],
  }), [rows, column, ratio, title, scenario])
  return <EChart option={option} height={200} ariaLabel={title} />
}

/** Scenarios page (Streamlit _scenarios_page): comparison, countermeasure simulation, trade-off. */
export default function ScenariosPage({ plan }: { plan: PlanSummary }) {
  const { t, metric, scenario } = useLabels()
  const view = useScenarios()
  const data: ScenariosView | undefined = view.data
  const render = useMemo(() => {
    const r: Record<string, (v: Row[string]) => string> = { Scenario: (v) => scenario(String(v)) }
    for (const c of data?.comparison_columns ?? []) {
      if (c.endsWith('_Change')) r[c] = (v) => (isRatio(c.slice(0, -7)) ? formatPoints(v) : formatSignedQuantity(v))
    }
    return r
  }, [data, scenario])

  return (
    <Box component="section" aria-labelledby="page-scenarios">
      {plan.live && <LivePanel key={JSON.stringify(plan.live)} settings={plan.live} />}
      <Typography id="page-scenarios" variant="h1" sx={{ mb: 0.5 }}>{t('shell.scenarios.title')}</Typography>
      <Typography color="text.secondary" sx={{ mb: 2 }}>{t('shell.scenarios.subtitle')}</Typography>
      {view.isError && <Alert severity="error">{t('web.plan.failed')}</Alert>}
      {!data ? <Skeleton variant="rounded" height={400} /> : (
        <>
          <Card sx={{ mb: 2 }}>
            <Grid container spacing={3}>
              <Grid size={{ xs: 12, md: 6 }}><ScenarioBar rows={data.comparison} column="Demand_Fulfillment_Rate" ratio title={metric('Demand_Fulfillment_Rate')} /></Grid>
              <Grid size={{ xs: 12, md: 6 }}><ScenarioBar rows={data.comparison} column="Ending_Backlog" ratio={false} title={`${metric('Ending_Backlog')} · ${t('shell.unit.units')}`} /></Grid>
            </Grid>
            <Typography variant="h4" component="h2" sx={{ mt: 2, mb: 1 }}>{t('nav.scenario_comparison')}</Typography>
            <DataTable rows={data.comparison} columns={['Scenario', ...data.comparison_columns]} render={render} label={t('nav.scenario_comparison')} />
            <Accordion disableGutters variant="outlined" sx={{ mt: 2 }}>
              <AccordionSummary expandIcon={<ExpandMoreIcon />}><TableChartIcon fontSize="small" sx={{ mr: 1 }} />{t('shell.scenarios.all_columns')}</AccordionSummary>
              <AccordionDetails><DataTable rows={data.all} columns={data.all_columns} render={{ Scenario: (v) => String(v) }} label={t('shell.scenarios.all_columns')} /></AccordionDetails>
            </Accordion>
          </Card>
          <Card title={t('cm.title')} caption={t('cm.caption')} sx={{ mb: 2 }}><Countermeasures /></Card>
          <Card><Tradeoff view={data} /></Card>
        </>
      )}
    </Box>
  )
}
