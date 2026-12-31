import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import TableChartIcon from '@mui/icons-material/TableChart'
import { Accordion, AccordionDetails, AccordionSummary, Alert, Box, Button, Chip, Skeleton, Stack, Tab, Tabs, Typography } from '@mui/material'
import { useTheme } from '@mui/material/styles'
import { useMemo, useState } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import { useScenarios, type PlanSummary, type Row, type ScenariosView } from '../api/plan'
import { useRisks } from '../api/pages'
import Card from '../components/Card'
import EChart from '../components/charts/EChart'
import DataTable from '../components/DataTable'
import LivePanel from '../components/LivePanel'
import PageHeader from '../components/PageHeader'
import MetricHelp from '../components/MetricHelp'
import { CustomizeView } from '../components/ViewPreferences'
import { useViewPreferences, type ViewSection } from '../lib/viewPreferences'
import Countermeasures from '../components/scenarios/Countermeasures'
import Tradeoff from '../components/scenarios/Tradeoff'
import { ScenarioRisk } from './RisksPage'
import { formatPoints, formatQuantity, formatRatio, formatSignedQuantity } from '../lib/format'
import { isRatio, useLabels } from '../lib/labels'
import { withReturn } from '../lib/contextLinks'
import { useUrlTab } from '../lib/navigation'

function ScenarioBar({ rows, column, ratio, title }: { rows: Row[]; column: string; ratio: boolean; title: string }) {
  const { scenario } = useLabels()
  const theme = useTheme()
  const option = useMemo(() => ({
    title: { text: title, left: 0, textStyle: { fontSize: 13, fontWeight: 600 } },
    grid: { left: 8, right: 24, top: 32, bottom: 8, containLabel: true },
    xAxis: { type: 'value', axisLabel: { hideOverlap: true, formatter: (v: number) => (ratio ? `${Math.round(v * 100)}%` : formatQuantity(v)) } },
    yAxis: { type: 'category', inverse: true, data: rows.map((r) => scenario(String(r.Scenario))) },
    tooltip: { trigger: 'item', valueFormatter: (v: number) => (ratio ? formatRatio(v) : formatQuantity(v)) },
    series: [{ type: 'bar', barWidth: 18, data: rows.map((r) => ({ value: r[column],
      itemStyle: { color: r.Scenario === 'Baseline' ? theme.palette.text.secondary : theme.palette.primary.main, borderRadius: [0, 3, 3, 0] } })) }],
  }), [rows, column, ratio, title, scenario, theme])
  return <EChart option={option} height={200} ariaLabel={title} />
}

const SECTIONS: readonly ViewSection[] = [
  { id: 'comparisonTable', label: 'web.ia.section.scenarios.comparison', defaultVisible: false },
  { id: 'allColumns', label: 'web.ia.section.scenarios.all', defaultVisible: false },
  { id: 'tradeoff', label: 'web.ia.section.scenarios.tradeoff', defaultVisible: true },
  { id: 'risk', label: 'web.ia.section.scenarios.risk', defaultVisible: false },
]

/** Scenarios page (Streamlit _scenarios_page): comparison, countermeasure simulation, trade-off. */
export default function ScenariosPage({ plan }: { plan: PlanSummary }) {
  const { t, metric, scenario } = useLabels()
  const [params] = useSearchParams()
  const location = useLocation()
  const selected = params.get('scenario')
  const riskScenario = selected && plan.scenarios?.includes(selected) ? selected : plan.scenarios?.[0] ?? ''
  const [riskOpen, setRiskOpen] = useState(params.get('view') === 'risk')
  const prefs = useViewPreferences('scenarios', SECTIONS)
  const showRisk = prefs.visible('risk') || params.get('view') === 'risk'
  const riskView = useRisks(showRisk && riskOpen ? riskScenario : '')
  const view = useScenarios()
  const [metricView, setMetricView] = useUrlTab('metric', ['fulfillment', 'backlog'], true)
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
      <PageHeader id="page-scenarios" title={t('shell.scenarios.title')} subtitle={t('shell.scenarios.subtitle')}
        aside={<Stack direction="row" sx={{ gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
          {selected && plan.scenarios?.includes(selected) && <Chip label={t('web.scenarios.context', { scenario: scenario(selected) })} variant="outlined" />}
          <CustomizeView sections={SECTIONS} values={prefs.values} onChange={prefs.change} onReset={prefs.reset} />
        </Stack>} />
      {plan.live && <Accordion disableGutters variant="outlined" sx={{ mb: 2 }}>
        <AccordionSummary expandIcon={<ExpandMoreIcon />}><Typography component="h2" variant="h4">{t('web.scenarios.adjust')}</Typography></AccordionSummary>
        <AccordionDetails><LivePanel key={JSON.stringify(plan.live)} settings={plan.live} /></AccordionDetails>
      </Accordion>}
      {view.isError && <Alert severity="error">{t('web.plan.failed')}</Alert>}
      {!data && !view.isError ? <Skeleton variant="rounded" height={400} /> : data ? (
        <>
          <Box sx={{ mb: 3 }} data-view-focus>
            <Typography component="h2" variant="h2" sx={{ mb: 1 }}>{t('nav.scenario_comparison')}<MetricHelp metric="Demand_Fulfillment_Rate" /></Typography>
            <Tabs value={metricView} onChange={(_, value: 'fulfillment' | 'backlog') => setMetricView(value)} sx={{ borderBottom: 1, borderColor: 'divider', mb: 2, '& .MuiTab-root': { minHeight: 44 } }}>
              <Tab value="fulfillment" label={metric('Demand_Fulfillment_Rate')} />
              <Tab value="backlog" label={metric('Ending_Backlog')} />
            </Tabs>
            {metricView === 'fulfillment' ? <ScenarioBar rows={data.comparison} column="Demand_Fulfillment_Rate" ratio title={metric('Demand_Fulfillment_Rate')} />
              : <ScenarioBar rows={data.comparison} column="Ending_Backlog" ratio={false} title={`${metric('Ending_Backlog')} · ${t('shell.unit.units')}`} />}
            {prefs.visible('comparisonTable') && <Accordion disableGutters variant="outlined" sx={{ mt: 2 }}>
              <AccordionSummary expandIcon={<ExpandMoreIcon />}>{t('web.scenarios.comparison_table')}</AccordionSummary>
              <AccordionDetails><DataTable rows={data.comparison} columns={['Scenario', ...data.comparison_columns]} render={render} label={t('nav.scenario_comparison')} /></AccordionDetails>
            </Accordion>}
            {prefs.visible('allColumns') && <Accordion disableGutters variant="outlined" sx={{ mt: 1 }}>
              <AccordionSummary expandIcon={<ExpandMoreIcon />}><TableChartIcon fontSize="small" sx={{ mr: 1 }} />{t('shell.scenarios.all_columns')}</AccordionSummary>
              <AccordionDetails><DataTable rows={data.all} columns={data.all_columns} render={{ Scenario: (v) => String(v) }} label={t('shell.scenarios.all_columns')} /></AccordionDetails>
            </Accordion>}
          </Box>
          <Button component={Link} size="small" to={withReturn(`/thisweek?scenario=${encodeURIComponent(riskScenario)}`, `${location.pathname}${location.search}`)}
            sx={{ mb: 2 }}>{t('web.ia.review_actions')}</Button>
          <Card title={t('cm.title')} caption={t('cm.caption')} sx={{ mb: 2 }}><Countermeasures /></Card>
          {prefs.visible('tradeoff') && <Card><Tradeoff view={data} /></Card>}
          {showRisk && <Accordion disableGutters variant="outlined" expanded={riskOpen} onChange={(_, open) => setRiskOpen(open)} sx={{ mt: 2 }}>
            <AccordionSummary expandIcon={<ExpandMoreIcon />}>{t('nav.scenario_risk')}</AccordionSummary>
            <AccordionDetails>{riskView.data?.available ? <ScenarioRisk view={riskView.data} />
              : riskView.isError ? <Alert severity="error">{t('web.plan.failed')}</Alert> : <Skeleton variant="rounded" height={180} />}</AccordionDetails>
          </Accordion>}
        </>
      ) : null}
    </Box>
  )
}
