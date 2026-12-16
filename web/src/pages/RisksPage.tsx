import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import RestartAltIcon from '@mui/icons-material/RestartAlt'
import TableChartIcon from '@mui/icons-material/TableChart'
import TuneIcon from '@mui/icons-material/Tune'
import {
  Accordion, AccordionDetails, AccordionSummary, Alert, Box, Button, Grid, Paper, Skeleton, Stack, Tab, Tabs, TextField,
  Typography,
} from '@mui/material'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useAllocationDetail, useRisks, useThresholds, type InvestigationEntry, type RisksView, type Thresholds } from '../api/pages'
import { useOverview, type PlanSummary, type Row } from '../api/plan'
import DataTable from '../components/DataTable'
import RiskAlert from '../components/overview/RiskAlert'
import InvestigationTab from '../components/risks/InvestigationTab'
import PlantTab from '../components/risks/PlantTab'
import ProductTab from '../components/risks/ProductTab'
import { SectionTitle, Md } from '../components/risks/shared'
import ScenarioSwitch from '../components/ScenarioSwitch'
import { formatPoints, formatSignedQuantity } from '../lib/format'
import { isRatio, useLabels } from '../lib/labels'
import { translateRisk } from '../lib/riskText'
import { useScenario } from '../lib/useScenario'

const TABS = ['product', 'plant', 'rca', 'scenario'] as const
type TabId = (typeof TABS)[number]
const TAB_LABELS: Record<TabId, string> = { product: 'nav.product_risk', plant: 'nav.plant_bottlenecks', rca: 'nav.root_cause_investigation', scenario: 'nav.scenario_risk' }
const AT_RISK = ['at_risk_fulfillment_below', 'at_risk_unfulfilled_above', 'at_risk_ending_backlog_above', 'at_risk_lost_sales_above']
const WATCH = ['watch_coverage_below', 'watch_ending_inventory_at_or_below']

/** "Risk criteria" (Streamlit _risk_threshold_settings): display analysis only; no re-planning. */
function ThresholdSettings({ thresholds }: { thresholds: Thresholds }) {
  const { t } = useLabels()
  const save = useThresholds()
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(Object.entries(thresholds.values).map(([k, v]) => [k, String(v)])))
  const valid = (name: string, text: string) => text !== '' && Number(text) >= 0 && (thresholds.kinds[name] !== 'rate' || Number(text) <= 100)
  const commit = () => {
    if (Object.entries(values).every(([k, v]) => valid(k, v))) {
      const numbers = Object.fromEntries(Object.entries(values).map(([k, v]) => [k, Number(v)]))
      if (Object.entries(numbers).some(([k, v]) => v !== thresholds.values[k])) save.mutate({ values: numbers })
    }
  }
  const field = (name: string) => (
    <TextField key={name} size="small" type="number" fullWidth sx={{ mb: 1.5 }} label={t(`risk.cfg.${name}`)} value={values[name] ?? ''}
      error={!valid(name, values[name] ?? '')} onChange={(e) => setValues((s) => ({ ...s, [name]: e.target.value }))}
      onBlur={commit} onKeyDown={(e) => e.key === 'Enter' && commit()}
      slotProps={{ htmlInput: { min: 0, max: thresholds.kinds[name] === 'rate' ? 100 : undefined, step: 1 } }} />
  )
  return (
    <Accordion disableGutters variant="outlined" sx={{ mb: 2 }}>
      <AccordionSummary expandIcon={<ExpandMoreIcon />}>
        <TuneIcon fontSize="small" sx={{ mr: 1 }} />{t('risk.cfg.title') + (thresholds.is_default ? '' : t('risk.cfg.custom_suffix'))}
      </AccordionSummary>
      <AccordionDetails>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>{t('risk.cfg.intro')}</Typography>
        <Grid container spacing={3}>
          <Grid size={{ xs: 12, md: 6 }}><Typography sx={{ fontWeight: 600, mb: 1.5 }}>{t('risk.cfg.at_risk')}</Typography>{AT_RISK.map(field)}</Grid>
          <Grid size={{ xs: 12, md: 6 }}><Typography sx={{ fontWeight: 600, mb: 1.5 }}>{t('risk.cfg.watch')}</Typography>{WATCH.map(field)}</Grid>
        </Grid>
        <Button size="small" startIcon={<RestartAltIcon />} disabled={thresholds.is_default || save.isPending}
          onClick={() => save.mutate({ reset: true })}>{t('risk.cfg.reset')}</Button>
      </AccordionDetails>
    </Accordion>
  )
}

function ScenarioRisk({ view }: { view: RisksView }) {
  const { t, scenario, zh, localize } = useLabels()
  const changeRender = (rows: Row[]) => {
    const render: Record<string, (v: Row[string]) => string> = {
      Scenario: (v) => scenario(String(v)), Risk_Reason: (v) => translateRisk(v, t, zh), Risk_Category: (v) => localize(v),
    }
    for (const c of Object.keys(rows[0] ?? {})) {
      if (c.endsWith('_Change')) {
        const base = c.replace(/_Change$/, '')
        render[c] = (v) => (isRatio(base) || base === 'Demand_Fulfillment' ? formatPoints(v) : formatSignedQuantity(v))
      }
    }
    return render
  }
  const risk = view.scenario_risk
  return (
    <>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>{t('ui.planning_risk_summary.6633c852c384')}</Typography>
      <DataTable rows={risk.comparison} label={t('nav.scenario_risk')} render={changeRender(risk.comparison)} />
      {risk.product_changes && (
        <>
          <SectionTitle><Md text={t('ui.planning_risk_summary.b21b25c166bb')} /></SectionTitle>
          {risk.product_changes.length === 0 ? <Alert severity="info">{t('ui.planning_risk_summary.81410b91ff2c')}</Alert>
            : <DataTable rows={risk.product_changes} label={t('ui.planning_risk_summary.b21b25c166bb').replaceAll('**', '')} render={changeRender(risk.product_changes)} />}
        </>
      )}
      {risk.plant_changes && (
        <>
          <SectionTitle><Md text={t('ui.planning_risk_summary.3f6ef62a835c')} /></SectionTitle>
          {risk.plant_changes.length === 0 ? <Alert severity="info">{t('ui.planning_risk_summary.3a5f3bbb7287')}</Alert>
            : <DataTable rows={risk.plant_changes} label={t('ui.planning_risk_summary.3f6ef62a835c').replaceAll('**', '')} render={changeRender(risk.plant_changes)} />}
        </>
      )}
    </>
  )
}

function AllocationDetail({ view }: { view: RisksView }) {
  const { t } = useLabels()
  const [open, setOpen] = useState(false)
  const detail = useAllocationDetail(view.scenario, open)
  return (
    <Accordion disableGutters variant="outlined" sx={{ mt: 2 }} expanded={open} onChange={(_, v) => setOpen(v)}>
      <AccordionSummary expandIcon={<ExpandMoreIcon />}><TableChartIcon fontSize="small" sx={{ mr: 1 }} />{t('nav.capacity_allocation_detail')}</AccordionSummary>
      <AccordionDetails>
        {detail.data ? <DataTable rows={detail.data} columns={view.allocation_columns} label={t('nav.capacity_allocation_detail')} height={480} />
          : <Skeleton variant="rounded" height={240} />}
      </AccordionDetails>
    </Accordion>
  )
}

/** Risks page (Streamlit _risks_page and _planning_risk_summary): four tabs kept in the URL for hand-offs. */
export default function RisksPage({ plan }: { plan: PlanSummary }) {
  const { t, scenario: scenarioLabel } = useLabels()
  const scenarios = plan.scenarios ?? []
  const [scenario, setScenario] = useScenario(scenarios)
  const [params, setParams] = useSearchParams()
  const view = useRisks(scenario)
  const overview = useOverview(scenario)
  const get = (key: string) => params.get(key)
  const requested = get('tab') as TabId | null
  // Hand-offs without a tab: a line opens Plant bottlenecks; a week or a product opens Root cause investigation.
  const tab: TabId = requested && TABS.includes(requested) ? requested : get('line') ? 'plant' : get('week') ? 'rca' : 'product'
  const update = (changes: Record<string, string | null | undefined>) => setParams((p) => {
    for (const [key, value] of Object.entries(changes)) {
      if (value === null || value === undefined || value === '') p.delete(key)
      else p.set(key, value)
    }
    return p
  }, { replace: true })
  const investigate = (entry: InvestigationEntry) => update({ tab: 'rca', plant: entry.plant ?? null, product: entry.product ?? null, week: entry.week ?? null, line: null })
  const handoff = get('from') === 'comparison' && get('product')
  const data = view.data

  return (
    <Box component="section" aria-labelledby="page-risks">
      <Typography id="page-risks" variant="h1" sx={{ mb: 0.5 }}>{t('shell.risks.title')}</Typography>
      <Typography color="text.secondary" sx={{ mb: 2 }}>{t('shell.risks.subtitle')}</Typography>
      {handoff && <Alert severity="info" sx={{ mb: 2 }}>{t('workflow.handoff', { scenario: scenarioLabel(scenario), product: get('product') })}</Alert>}
      <Stack sx={{ mb: 2 }}>
        <ScenarioSwitch scenarios={scenarios} value={scenario}
          onChange={(s) => { setScenario(s); update({ scenario: s, plant: null, product: null, week: null, line: null }) }} />
      </Stack>
      {overview.data && <RiskAlert data={overview.data} link={false} />}
      {view.isError && <Alert severity="error">{t('web.plan.failed')}</Alert>}
      {!data ? <Skeleton variant="rounded" height={420} /> : !data.available ? <Alert severity="info">{t('ui.planning_risk_summary.91c42de7a28e')}</Alert> : (
        <>
          <ThresholdSettings key={JSON.stringify(data.thresholds.values)} thresholds={data.thresholds} />
          <Paper sx={{ px: 2.5, pb: 2.5 }}>
            <Tabs value={tab} onChange={(_, v: TabId) => update({ tab: v })} variant="scrollable" sx={{ mb: 2, borderBottom: 1, borderColor: 'divider' }}>
              {TABS.map((id) => <Tab key={id} value={id} label={t(TAB_LABELS[id])} />)}
            </Tabs>
            {tab === 'product' && <ProductTab view={data} product={get('product')} onProduct={(product) => update({ product })}
              onInvestigate={(product, week) => investigate({ product, week })} />}
            {tab === 'plant' && <PlantTab scenario={scenario} plants={data.plants} plantTable={data.plant_table} plant={get('plant')}
              line={get('line')} product={get('product')} onPlant={(plant) => update({ plant, line: null, product: null })}
              onLine={(line) => update({ line })} onProduct={(product) => update({ product })}
              onInvestigate={(plant, product, week) => investigate({ plant, product, week })} />}
            {tab === 'rca' && <InvestigationTab scenario={scenario} entry={{ plant: get('plant'), product: get('product'), week: get('week') }}
              onEntry={(entry) => update({ plant: entry.plant ?? null, product: entry.product ?? null, week: entry.week ?? null })} />}
            {tab === 'scenario' && <ScenarioRisk view={data} />}
          </Paper>
          <AllocationDetail view={data} />
        </>
      )}
    </Box>
  )
}
