import DownloadIcon from '@mui/icons-material/Download'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import {
  Accordion, AccordionDetails, AccordionSummary, Alert, Box, Button, FormControl, FormControlLabel, Grid, InputLabel,
  MenuItem, Paper, Select, Skeleton, Switch, Tooltip, Typography,
} from '@mui/material'
import type { TFunction } from 'i18next'
import { useState } from 'react'
import { evidenceUrl, useInvestigation, type Investigation, type InvestigationEntry, type VerdictMessage } from '../../api/pages'
import { formatQuantity, formatRatio } from '../../lib/format'
import { useLabels } from '../../lib/labels'
import { reasonText, translateRisk, unitText } from '../../lib/riskText'
import DataTable from '../DataTable'
import MetricHelp from '../MetricHelp'
import { Md, SectionTitle } from './shared'

function verdictText(message: VerdictMessage, data: Investigation, t: TFunction): string {
  const v = data.verdict.values
  const values = { qty: formatQuantity(v.qty), plant: v.plant, util: formatRatio(v.util), k: v.k, n: v.n, unit: unitText(v.unit, t) }
  switch (message.key) {
    case 'rca.verdict.binding':
    case 'rca.binding':
      return t(message.key, { ...values, reason: reasonText(message.reason!, t) })
    case 'rca.verdict.capacity':
      return t(message.key, { ...values, before: message.before, workload: formatQuantity(message.workload) })
    case 'rca.verdict.not_capacity':
      return t(message.key, { ...values, remaining: formatQuantity(message.remaining) })
    case 'rca.verdict.met':
      return t(message.key) + (message.backlog ? t('rca.verdict.backlog', { n: formatQuantity(message.backlog) }) : '')
    default:
      return t(message.key, values)
  }
}

function Metric({ label, value, help }: { label: string; value: string; help?: string }) {
  return (
    <Paper variant="outlined" sx={{ p: 1.5 }}>
      <Typography variant="body2" color="text.secondary">{label}<MetricHelp text={help} /></Typography>
      <Typography sx={{ fontSize: '1.5rem', fontWeight: 600 }}>{value}</Typography>
    </Paper>
  )
}

/** Root cause investigation (Streamlit _root_cause_investigation): plant → product → week, conclusion first. */
export default function InvestigationTab({ scenario, entry, onEntry, showPeers = true, showAdjacent = true, showEvidence = true }: {
  scenario: string; entry: InvestigationEntry; onEntry: (entry: InvestigationEntry) => void
  showPeers?: boolean; showAdjacent?: boolean; showEvidence?: boolean
}) {
  const { t, zh, metric } = useLabels()
  const [evidence, setEvidence] = useState(false)
  const view = useInvestigation(scenario, entry, evidence)
  const data = view.data
  if (view.isError) return <Alert severity="warning">{t('ui.root_cause_investigation.f0fbb975f965')}</Alert>
  if (!data) return <Skeleton variant="rounded" height={360} />
  const sel = data.selection
  const v = data.verdict.values
  const select = (id: string, label: string, value: string, options: { value: string; label: string }[], change: (v: string) => void) => (
    <FormControl size="small" fullWidth>
      <InputLabel id={id}>{label}</InputLabel>
      <Select labelId={id} label={label} value={value} onChange={(e) => change(String(e.target.value))}>
        {options.map((o) => <MenuItem key={o.value} value={o.value}>{o.label}</MenuItem>)}
      </Select>
    </FormControl>
  )
  return (
    <Box sx={{ opacity: view.isFetching ? 0.6 : 1, transition: 'opacity .2s' }}>
      <Grid container spacing={2} sx={{ mb: 2 }}>
        <Grid size={{ xs: 12, md: 4 }}>
          {select('rca-plant', t('display.4a61303a5565'), sel.plant,
            data.options.plants.map((p) => ({ value: p, label: p })), (plant) => onEntry({ plant }))}
        </Grid>
        <Grid size={{ xs: 12, md: 4 }}>
          {select('rca-product', t('display.626737fab70d'), sel.product,
            data.options.products.map((p) => ({ value: p.id, label: `${p.name} (${p.id})` })), (product) => onEntry({ plant: sel.plant, product }))}
        </Grid>
        <Grid size={{ xs: 12, md: 4 }}>
          {select('rca-week', t('display.f2f0b976b6fa'), sel.week,
            data.options.weeks.map((w) => ({ value: w.week, label: w.problem ? `${w.week}  ${t('rca.problem_mark')}` : w.week })),
            (week) => onEntry({ plant: sel.plant, product: sel.product, week }))}
        </Grid>
      </Grid>
      <Box data-view-focus>
      <Typography sx={{ mb: 1 }}><Md text={t('rca.header', { product: sel.product_name, plant: sel.plant, week: sel.week })} /></Typography>
      {data.verdict.messages.map((m) => <Alert key={m.key} severity={m.severity} sx={{ mb: 1 }}>{verdictText(m, data, t)}</Alert>)}
      <Grid container spacing={1.5} sx={{ mb: 2 }}>
        <Grid size={{ xs: 12, md: 4 }}><Metric label={t('rca.metric.unmet')} value={formatQuantity(v.qty)} /></Grid>
        <Grid size={{ xs: 12, md: 4 }}><Metric label={t('rca.metric.utilization')} value={formatRatio(v.util)} /></Grid>
        <Grid size={{ xs: 12, md: 4 }}>
          <Metric label={t('rca.metric.order')} value={t('rca.metric.order_value', { k: v.k, n: v.n })}
            help={t('rca.metric.order_help', { priority: data.verdict.priority })} />
        </Grid>
      </Grid>
      </Box>
      <Typography><Md text={t('rca.signals')} /></Typography>
      <Box component="ul" sx={{ mt: 0.5, mb: 1 }}>{data.signals.map((s) => <li key={s}><Typography variant="body2">{translateRisk(s, t, zh)}</Typography></li>)}</Box>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>{t('ui.root_cause_investigation.c3a4a7323672')}</Typography>
      {showPeers && <><SectionTitle><Md text={t('rca.peers_title', { plant: sel.plant })} /></SectionTitle>
        <DataTable rows={data.peers} label={t('rca.peers_title', { plant: sel.plant }).replaceAll('**', '')}
          render={{ Selected: (value) => (value ? '●' : '') }} header={(c) => (c === 'Selected' ? '' : metric(c))} widths={{ Selected: 48 }} /></>}
      {showAdjacent && <><SectionTitle><Md text={t('rca.adjacent_title')} /></SectionTitle>
        <DataTable rows={data.adjacent} label={t('rca.adjacent_title').replaceAll('**', '')} /></>}
      {showEvidence && <><Tooltip describeChild title={t('rca.show_evidence_help')} placement="top-start">
        <FormControlLabel sx={{ mt: 2 }} control={<Switch checked={evidence} onChange={(e) => setEvidence(e.target.checked)} />}
          label={t('rca.show_evidence')} />
      </Tooltip>
      {evidence && data.evidence && (
        <Box sx={{ mt: 1 }}>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>{t('ui.root_cause_investigation.4018265c1bf5')}</Typography>
          {data.evidence.map((e) => (
            <Accordion key={e.name} disableGutters variant="outlined">
              <AccordionSummary expandIcon={<ExpandMoreIcon />}>{t('ui.root_cause_investigation.a4f8e29dd2a8', { p0: e.name })} · {e.rows.length}</AccordionSummary>
              <AccordionDetails>
                <Typography variant="caption" color="text.secondary">{t('ui.root_cause_investigation.35bd85700ac8', { p0: e.artifact })}</Typography>
                {e.rows.length === 0
                  ? <Alert severity="info" sx={{ my: 1 }}>{t('web.risks.no_evidence_rows')}</Alert>
                  : <DataTable rows={e.rows} label={e.name} showTechnical />}
                <Button size="small" sx={{ mt: 1 }} startIcon={<DownloadIcon />} component="a"
                  href={evidenceUrl(e.name, scenario, { plant: sel.plant, product: sel.product, week: sel.week })}>
                  {t('ui.root_cause_investigation.4dea83904a8a', { p0: e.name })}
                </Button>
              </AccordionDetails>
            </Accordion>
          ))}
        </Box>
      )}</>}
    </Box>
  )
}
