import CompareArrowsIcon from '@mui/icons-material/CompareArrows'
import DownloadIcon from '@mui/icons-material/Download'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import {
  Accordion, AccordionDetails, AccordionSummary, Alert, Box, Button, Checkbox, Chip, FormControl, InputLabel,
  ListItemText, MenuItem, Select, Stack, Table, TableBody, TableCell, TableHead, TableRow, Tooltip, Typography,
} from '@mui/material'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { tradeoffCsvUrl, useTradeoff, type ScenariosView, type Tradeoff as TradeoffBody } from '../../api/plan'
import { useLabels } from '../../lib/labels'
import DataTable from '../DataTable'

const EXPORTS: [string, string][] = [['metrics', 'Download Comparison CSV'], ['cohort_membership', 'Download Comparison Cohort'],
  ['evidence_refs', 'Download Comparison Evidence References'], ['context', 'Download Comparison Context']]

function useRounded() {
  const { t } = useLabels()
  // dashboard/scenario_planning_app._rounded: one decimal; ratios as %, ratio changes in pp; quantities with unit.
  return (value: number | null, unit: string, delta = false): string => {
    if (value === null || !Number.isFinite(value)) return '—'
    const g = (n: number, sign: boolean) => `${sign && n >= 0 ? '+' : ''}${new Intl.NumberFormat('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(n)}`
    if (unit === 'ratio' || unit === 'percentage points') return delta ? `${g(value, true)} ${t('cmp.pp')}` : `${g(value * 100, false)}%`
    const shown = unit === 'EA' ? t('shell.unit.units') : unit === 'HOURS' ? t('ent.unit.hours') : unit === 'EqWU' ? t('ent.unit.capacity_units') : unit
    return `${g(value, delta)} ${shown}`.trim()
  }
}

function Result({ body }: { body: TradeoffBody }) {
  const { t, metric, scenario, code, localize, zh } = useLabels()
  const rounded = useRounded()
  const c = body.context
  const scope = c.scope
  const statusLabel = (s: string) => (t(`status.${s}.label`) !== `status.${s}.label` ? t(`status.${s}.label`) : s)
  const rows: [string, string][] = [
    [t('cmp.ctx.pair'), `${scenario(body.reference)} → ${scenario(body.candidate)}`],
    [t('cmp.ctx.scope'), t('cmp.ctx.scope_value', { products: scope.product_ids?.length ?? 0, plants: (scope.plant_ids ?? []).join(', '),
      start: scope.start_week ?? '—', end: scope.end_week ?? '—' })],
    [t('cmp.ctx.priorities'), body.priorities.length ? body.priorities.join(', ') : t('cmp.ctx.none')],
    [t('cmp.ctx.policy'), `${code(c.reference_policy ?? '—')} → ${code(c.candidate_policy ?? '—')} · ${t(`cmp.policy.${c.policy_comparison}`)}`],
    [t('cmp.ctx.inputs'), c.input_differences.join('; ') || t('cmp.ctx.none')],
    [t('cmp.ctx.comparable'), Object.entries(c.comparability).map(([s, n]) => `${statusLabel(s)} ${n}`).join(', ') || t('cmp.ctx.none')],
    [t('cmp.ctx.priority_changed'), String(c.priority_changed)],
  ]
  const tables: [string, typeof body.metrics][] = [['All Products', body.metrics.filter((m) => m.Cohort_ID === 'ALL')],
    ['Selected Cohort', body.metrics.filter((m) => m.Cohort_ID === 'SELECTED')], ['Complement', body.metrics.filter((m) => m.Cohort_ID === 'COMPLEMENT')]]
  const fieldHeader = (col: string) => metric(col)
  void zh
  return (
    <Box sx={{ mt: 2 }} data-testid="tradeoff-result">
      <Typography sx={{ fontWeight: 600, mb: 1 }}>{t('ui.scenario_tradeoff_analysis.5f1a54c23f19').replaceAll('**', '')}</Typography>
      <Table size="small" sx={{ mb: 2 }} aria-label={t('cmp.ctx.pair')}>
        <TableHead><TableRow><TableCell>{t('cmp.col.item')}</TableCell><TableCell>{t('cmp.col.value')}</TableCell></TableRow></TableHead>
        <TableBody>{rows.map(([k, v]) => <TableRow key={k}><TableCell sx={{ width: '30%' }}>{k}</TableCell><TableCell>{v}</TableCell></TableRow>)}</TableBody>
      </Table>
      <Table size="small" sx={{ mb: 2 }} aria-label={t('cmp.col.metric')}>
        <TableHead><TableRow>{['cmp.col.metric', 'cmp.col.reference', 'cmp.col.candidate', 'cmp.col.change'].map((k) =>
          <TableCell key={k} align={k === 'cmp.col.metric' ? 'left' : 'right'}>{t(k)}</TableCell>)}</TableRow></TableHead>
        <TableBody>{body.kpis.map((k) => (
          <TableRow key={k.Metric_ID}>
            <TableCell>{metric(k.Metric_ID)}</TableCell>
            <TableCell align="right">{rounded(k.Reference_Value, k.Unit)}</TableCell>
            <TableCell align="right">{rounded(k.Candidate_Value, k.Unit)}</TableCell>
            <TableCell align="right">{rounded(k.Delta, k.Delta_Unit, true)}</TableCell>
          </TableRow>))}</TableBody>
      </Table>
      {c.policy_comparison === 'POLICY_CONTRAST' && <Alert severity="warning" sx={{ mb: 1 }}>{t('ui.scenario_tradeoff_analysis.2255a08a7ddc')}</Alert>}
      {c.input_differences.length > 0 && <Alert severity="info" sx={{ mb: 1 }}>{localize('Changed conditioning inputs: ') + c.input_differences.join('; ')}</Alert>}
      <Typography variant="body2" color="text.secondary">{t('ui.scenario_tradeoff_analysis.fd7ebbcae50b')}</Typography>
      <Typography sx={{ fontSize: '1.5rem', fontWeight: 600, mb: 2 }}>{c.priority_changed}</Typography>
      <Accordion disableGutters variant="outlined">
        <AccordionSummary expandIcon={<ExpandMoreIcon />}>{t('cmp.details')}</AccordionSummary>
        <AccordionDetails><Box component="pre" sx={{ fontSize: 12, overflow: 'auto', maxHeight: 320, m: 0 }}>{JSON.stringify(body.raw_context, null, 2)}</Box></AccordionDetails>
      </Accordion>
      <Typography sx={{ fontWeight: 600, mt: 2, mb: 1 }}>{t('ui.scenario_tradeoff_analysis.fe1b3d2b174c').replaceAll('**', '')}</Typography>
      <DataTable rows={body.membership} label="membership" header={fieldHeader} />
      <Typography sx={{ fontWeight: 600, mt: 2, mb: 1 }}>{t('ui.scenario_tradeoff_analysis.2a8de18b4368').replaceAll('**', '')}</Typography>
      <DataTable rows={body.membership_changed} columns={Object.keys(body.membership[0] ?? {})} label="priority changed" header={fieldHeader} />
      <Typography sx={{ fontWeight: 600, mt: 2, mb: 1 }}>{t('ui.scenario_tradeoff_analysis.107667359ca6').replaceAll('**', '')}</Typography>
      <DataTable rows={body.summary} label="summary" header={fieldHeader} />
      {tables.map(([label, rowsOf]) => (
        <Accordion key={label} disableGutters variant="outlined">
          <AccordionSummary expandIcon={<ExpandMoreIcon />}>{localize(label)}</AccordionSummary>
          <AccordionDetails><DataTable rows={rowsOf} label={label} header={fieldHeader} /></AccordionDetails>
        </Accordion>
      ))}
      <Accordion disableGutters variant="outlined">
        <AccordionSummary expandIcon={<ExpandMoreIcon />}>{t('ui.scenario_tradeoff_analysis.76f4ed6440a1')}</AccordionSummary>
        <AccordionDetails><DataTable rows={body.metrics} columns={['Cohort_ID', 'Metric_ID', 'Order_Date', 'Comparability_Status', 'Reason']} label="reasons" header={fieldHeader} /></AccordionDetails>
      </Accordion>
      <Accordion disableGutters variant="outlined">
        <AccordionSummary expandIcon={<ExpandMoreIcon />}>{t('ui.scenario_tradeoff_analysis.5d1162605ac3')}</AccordionSummary>
        <AccordionDetails>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>{t('ui.scenario_tradeoff_analysis.7ad0bb282529')}</Typography>
          <DataTable rows={body.pool_context} label="pool context" header={fieldHeader} />
        </AccordionDetails>
      </Accordion>
      <Accordion disableGutters variant="outlined" sx={{ mb: 2 }}>
        <AccordionSummary expandIcon={<ExpandMoreIcon />}>{t('ui.scenario_tradeoff_analysis.3d6692708ba7')}</AccordionSummary>
        <AccordionDetails><DataTable rows={body.evidence} label="evidence" header={fieldHeader} /></AccordionDetails>
      </Accordion>
      <Stack direction="row" spacing={1} sx={{ flexWrap: 'wrap', rowGap: 1 }}>
        {EXPORTS.map(([name, label]) => (
          <Button key={name} variant="outlined" size="small" startIcon={<DownloadIcon />} href={tradeoffCsvUrl(name, body)}>{localize(label)}</Button>
        ))}
      </Stack>
    </Box>
  )
}

/** Scenario trade-off analysis (Streamlit _scenario_tradeoff_analysis); the comparison runs on the server. */
export default function Tradeoff({ view }: { view: ScenariosView }) {
  const { t, scenario, localize } = useLabels()
  const [reference, setReference] = useState('')
  const [candidate, setCandidate] = useState('')
  const [priorities, setPriorities] = useState<number[]>([])
  const [product, setProduct] = useState('')
  const compare = useTradeoff()
  const names = view.tradeoff_scenarios

  const run = (ref: string, cand: string, prio: number[]) => {
    if (ref && cand) compare.mutate({ reference: ref, candidate: cand, priorities: prio })
  }
  const choose = (ref: string, cand: string, prio = priorities) => {
    setReference(ref); setCandidate(cand); run(ref, cand, prio)
  }
  const body = compare.data && compare.data.reference === reference && compare.data.candidate === candidate ? compare.data : null

  return (
    <Box>
      <Stack direction="row" spacing={1} sx={{ alignItems: 'center', mb: 1 }}>
        <Typography variant="h3" component="h2">{t('nav.scenario_trade_off_analysis')}</Typography>
        <Tooltip title={t('ui.scenario_tradeoff_analysis.95cf7d4c2eff')}><Chip size="small" label="?" /></Tooltip>
      </Stack>
      {names.includes('Baseline') && (
        <Stack direction="row" spacing={1} sx={{ alignItems: 'center', mb: 2, flexWrap: 'wrap', rowGap: 1 }}>
          <Typography variant="body2" color="text.secondary">{t('shell.tradeoff.quick')}</Typography>
          {names.filter((s) => s !== 'Baseline').map((s) => (
            <Button key={s} size="small" variant={reference === 'Baseline' && candidate === s ? 'contained' : 'outlined'}
              startIcon={<CompareArrowsIcon />} onClick={() => choose('Baseline', s)}>{scenario(s)}</Button>
          ))}
        </Stack>
      )}
      <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} sx={{ mb: 1 }}>
        <FormControl size="small" sx={{ minWidth: 220 }}>
          <InputLabel id="ref-label">{t('ui.scenario_tradeoff_analysis.d085d703e7f0')}</InputLabel>
          <Select labelId="ref-label" label={t('ui.scenario_tradeoff_analysis.d085d703e7f0')} value={reference}
            onChange={(e) => { const r = e.target.value; const c = candidate === r ? '' : candidate; setCandidate(c); choose(r, c) }}>
            {names.map((s) => <MenuItem key={s} value={s}>{scenario(s)}</MenuItem>)}
          </Select>
        </FormControl>
        <FormControl size="small" sx={{ minWidth: 220 }}>
          <InputLabel id="cand-label">{t('ui.scenario_tradeoff_analysis.be83d15cbcbd')}</InputLabel>
          <Select labelId="cand-label" label={t('ui.scenario_tradeoff_analysis.be83d15cbcbd')} value={candidate}
            onChange={(e) => choose(reference, e.target.value)}>
            {names.filter((s) => s !== reference).map((s) => <MenuItem key={s} value={s}>{scenario(s)}</MenuItem>)}
          </Select>
        </FormControl>
        <FormControl size="small" sx={{ minWidth: 240 }}>
          <InputLabel id="prio-label">{t('ui.scenario_tradeoff_analysis.ce18aa647d9e')}</InputLabel>
          <Select multiple labelId="prio-label" label={t('ui.scenario_tradeoff_analysis.ce18aa647d9e')} value={priorities}
            renderValue={(v) => v.map((p) => t('priority.label', { value: p })).join(', ')}
            onChange={(e) => { const p = (e.target.value as number[]).sort(); setPriorities(p); run(reference, candidate, p) }}>
            {[1, 2, 3].map((p) => (
              <MenuItem key={p} value={p}><Checkbox checked={priorities.includes(p)} /><ListItemText primary={t('priority.label', { value: p })} /></MenuItem>
            ))}
          </Select>
        </FormControl>
      </Stack>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
        {localize('Selected reference priorities: ') + (priorities.length ? priorities.join(', ') : localize('None — SELECTED is empty / N/A'))}
      </Typography>
      {(!reference || !candidate) && <Alert severity="info">{t('ui.scenario_tradeoff_analysis.b8286fc9f389')}</Alert>}
      {compare.isPending && <Typography role="status">{t('web.loading')}</Typography>}
      {compare.isError && <Alert severity="error">{t('ui.scenario_tradeoff_analysis.b0bbd9d34b9c', { p0: (compare.error as Error).message })}</Alert>}
      {body && (
        <>
          <Result body={body} />
          <Typography sx={{ fontWeight: 600, mt: 3, mb: 1 }}>{t('ui.scenario_tradeoff_analysis.323f3bd1ba18').replaceAll('**', '')}</Typography>
          <Stack sx={{ alignItems: { md: 'center' } }} direction={{ xs: 'column', md: 'row' }} spacing={2}>
            <FormControl size="small" sx={{ minWidth: 220 }}>
              <InputLabel id="prod-label">{t('ui.scenario_tradeoff_analysis.438a10baeecb')}</InputLabel>
              <Select labelId="prod-label" label={t('ui.scenario_tradeoff_analysis.438a10baeecb')} value={product} onChange={(e) => setProduct(e.target.value)}>
                {view.product_ids.map((p) => <MenuItem key={p} value={p}>{p}</MenuItem>)}
              </Select>
            </FormControl>
            {(['reference', 'candidate'] as const).map((side) => (
              <Button key={side} variant="outlined" disabled={!product} component={Link}
                to={`/risks?scenario=${encodeURIComponent(side === 'reference' ? reference : candidate)}&product=${encodeURIComponent(product)}`}>
                {t('ui.scenario_tradeoff_analysis.825974e2ff04', { p0: t(`side.${side}`) })}
              </Button>
            ))}
          </Stack>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>{t('ui.scenario_tradeoff_analysis.f6b6bb772951')}</Typography>
        </>
      )}
    </Box>
  )
}
