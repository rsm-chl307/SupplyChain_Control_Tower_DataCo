import CheckCircleIcon from '@mui/icons-material/CheckCircle'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlined'
import DownloadIcon from '@mui/icons-material/Download'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import PlayArrowIcon from '@mui/icons-material/PlayArrow'
import RuleIcon from '@mui/icons-material/Rule'
import UploadFileIcon from '@mui/icons-material/UploadFile'
import {
  Accordion, AccordionDetails, AccordionSummary, Alert, Box, Button, Checkbox, Chip, FormControl, FormControlLabel, Grid,
  InputLabel, LinearProgress, Link, MenuItem, OutlinedInput, Paper, Select, Stack, Table, TableBody, TableCell, TableHead,
  TableRow, Tab, Tabs, TextField, ToggleButton, ToggleButtonGroup, Tooltip, Typography,
} from '@mui/material'
import { useState } from 'react'
import { Link as RouterLink } from 'react-router-dom'
import { useUrlTab } from '../lib/navigation'
import { ApiError, apiUrl } from '../api/client'
import {
  useCheckAndRun, useDataSchema, useInspection, usePublishedRun, useUploadAction,
  type DatasetDef, type DataForm, type DemandFormat, type ReadinessReport, type UploadInfo,
} from '../api/data'
import { usePlanJob } from '../api/plan'
import { useLabels } from '../lib/labels'
import PageHeader from '../components/PageHeader'
import { CustomizeView } from '../components/ViewPreferences'
import { useViewPreferences, type ViewSection } from '../lib/viewPreferences'

const DOWNLOAD_LABELS: Record<string, string> = {
  'performance_result.csv': 'Download KPI results', 'allocation_result.csv': 'Download allocation detail',
  'run_manifest.json': 'Download run manifest',
}
const PROVENANCE = ['USER_PROVIDED', 'SYNTHETIC', 'SYNTHETIC_EXAMPLE', 'DERIVED', 'REFERENCE_INPUT']
const NOT_PROVIDED = '— not provided —'

function Step({ n, title }: { n: number; title: string }) {
  return (
    <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center', mt: 3, mb: 1.5 }}>
      <Box sx={{ width: 28, height: 28, borderRadius: '50%', bgcolor: 'primary.main', color: 'primary.contrastText',
        display: 'grid', placeItems: 'center', fontWeight: 700, fontSize: 14 }}>{n}</Box>
      <Typography variant="h4" component="h3">{title}</Typography>
    </Stack>
  )
}

/** Demo plans and the active run's downloads (Streamlit _data_page and _published_outputs). */
function DemoAndOutputs({ showTechnical }: { showTechnical: boolean }) {
  const { t, code, localize } = useLabels()
  const job = usePlanJob()
  const run = usePublishedRun()
  const [loaded, setLoaded] = useState(false)
  const demo = (which: 'small' | 'extended') => { setLoaded(false); job.mutate({ kind: 'demo', which }, { onSuccess: () => setLoaded(true) }) }
  return (
    <>
      <Paper sx={{ p: 2, mb: 2 }}>
        <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} sx={{ alignItems: { md: 'center' } }}>
          <Typography sx={{ fontWeight: 600 }}>{t('shell.data.demo_plans')}</Typography>
          <Tooltip title={t('shell.demo.small_help')}>
            <span><Button variant="outlined" startIcon={<PlayArrowIcon />} disabled={job.isPending} onClick={() => demo('small')}>{t('shell.empty.load_demo')}</Button></span>
          </Tooltip>
          <Tooltip title={t('shell.demo.extended_help')}>
            <span><Button variant="outlined" startIcon={<PlayArrowIcon />} disabled={job.isPending} onClick={() => demo('extended')}>{t('shell.empty.load_extended')}</Button></span>
          </Tooltip>
        </Stack>
        {job.isPending && <LinearProgress sx={{ mt: 2 }} aria-label={t('shell.empty.loading')} />}
        {loaded && <Alert severity="success" sx={{ mt: 2 }}>{t('ui.sequential_views.c4663e34ece9')}</Alert>}
        {job.isError && <Alert severity="error" sx={{ mt: 2 }}>{t('web.plan.failed')}</Alert>}
      </Paper>
      {run.data?.loaded && (
        <Paper sx={{ p: 2, mb: 2 }} data-testid="published-outputs">
          <Typography sx={{ fontWeight: 600 }}>{t('ui.sequential_views.1658927c5cc2').replaceAll('**', '')}</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>
            {t('ui.sequential_views.8a560f0492ce', { p0: run.data.run_id, p1: code(run.data.data_mode ?? 'reference input'),
              p2: run.data.assumption_version, p3: code(run.data.interpretation) })}</Typography>
          <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1}>
            {(run.data.downloads ?? []).map((name) => (
              <Button key={name} variant="outlined" size="small" startIcon={<DownloadIcon />} component="a"
                href={apiUrl(`/api/data/outputs/${name}`)} download={name}>{localize(DOWNLOAD_LABELS[name] ?? name)}</Button>
            ))}
          </Stack>
          {showTechnical && <Accordion disableGutters variant="outlined" sx={{ mt: 1.5 }}>
            <AccordionSummary expandIcon={<ExpandMoreIcon />}>{t('ui.sequential_views.c4f973bed87a')}</AccordionSummary>
            <AccordionDetails><Box component="pre" sx={{ m: 0, fontSize: 12, overflow: 'auto', maxHeight: 360 }}>
              {JSON.stringify(run.data.details, null, 2)}</Box></AccordionDetails>
          </Accordion>}
        </Paper>
      )}
    </>
  )
}

function columnHelp(def: DatasetDef, format: DemandFormat, t: ReturnType<typeof useLabels>['t']) {
  const lines: string[] = []
  if (def.id === 'demand') lines.push(t(format === 'WEEKLY' ? 'upload.format.demand_weekly' : 'upload.format.demand_orders'))
  lines.push(t(def.template && !(def.id === 'demand' && format !== 'WEEKLY') ? 'upload.format.intro' : 'upload.format.intro_no_template'))
  def.columns.forEach((column, i) => lines.push(t('upload.format.line', { n: i + 1, column,
    tag: def.required.includes(column) ? t('upload.required') : t('upload.optional'), text: t(`upload.col.${column}`) }).replaceAll('`', '')))
  lines.push(t('upload.format.order_note'))
  return lines
}

function UploadSlot({ def, upload, format, disabled }: { def: DatasetDef; upload?: UploadInfo; format: DemandFormat; disabled: boolean }) {
  const { t, localize } = useLabels()
  const action = useUploadAction()
  const [error, setError] = useState<string | null>(null)
  const send = (file: File | undefined) => {
    if (!file) return
    setError(null)
    action.mutate({ kind: 'put', dataset: def.id, file }, {
      onError: (e) => {
        if (!(e instanceof ApiError)) return setError(t('web.data.refused'))
        if (e.code === 'DATA_CSV_INVALID') return setError(`${t('diagnostic.summary')} ${e.params.message ?? ''}`)
        const key = `web.data.refused.${e.code.replace('DATA_', '')}`
        setError(t(key, e.params) === key ? t('web.data.refused') : t(key, e.params))
      },
    })
  }
  const required = def.group === 'required'
  return (
    <Paper variant="outlined" sx={{ p: 1.5, height: '100%' }} data-testid={`upload-${def.id}`}>
      <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'flex-start', gap: 1 }}>
        <Tooltip title={<Box sx={{ whiteSpace: 'pre-line' }}>{columnHelp(def, format, t).join('\n')}</Box>}>
          <Typography sx={{ fontWeight: 600 }}>{t('ui.user_csv_upload_workflow.8cbaa55a52ef', { p0: localize(def.label),
            p1: required ? t('upload.required') : t('upload.optional') })}</Typography>
        </Tooltip>
        {upload && !disabled && <CheckCircleIcon color="success" fontSize="small" />}
      </Stack>
      <Typography variant="caption" color="text.secondary" component="div" sx={{ mb: 1 }}>
        {t('web.data.columns', { columns: def.columns.join(', ') })}</Typography>
      {disabled ? <Typography variant="body2" color="text.secondary">{t('upload.lines.replaced')}</Typography> : (
        <Stack direction="row" spacing={1} sx={{ alignItems: 'center', flexWrap: 'wrap' }} useFlexGap>
          <Button size="small" variant={upload ? 'text' : 'outlined'} component="label" startIcon={<UploadFileIcon />} disabled={action.isPending}>
            {upload ? t('web.data.replace') : t('web.data.choose')}
            <input hidden type="file" accept=".csv,text/csv" aria-label={localize(def.label)}
              onChange={(e) => { send(e.target.files?.[0]); e.target.value = '' }} />
          </Button>
          {upload && <>
            <Typography variant="body2">{t('web.data.file', { name: upload.name, rows: upload.rows.toLocaleString('en-US') })}</Typography>
            <Button size="small" color="inherit" startIcon={<DeleteOutlineIcon />} disabled={action.isPending}
              onClick={() => action.mutate({ kind: 'remove', dataset: def.id })}>{t('web.data.remove')}</Button>
          </>}
        </Stack>
      )}
      {action.isPending && <LinearProgress sx={{ mt: 1 }} />}
      {error && <Alert severity="error" sx={{ mt: 1 }}>{error}</Alert>}
    </Paper>
  )
}

function Report({ report, showTechnical }: { report: ReadinessReport; showTechnical: boolean }) {
  const { t, localize, metric } = useLabels()
  const table = (rows: Record<string, unknown>[], columns: string[]) => (
    <Table size="small" sx={{ mb: 2 }}>
      <TableHead><TableRow>{columns.map((c) => <TableCell key={c} sx={{ fontWeight: 600 }}>{metric(c)}</TableCell>)}</TableRow></TableHead>
      <TableBody>{rows.map((r, i) => <TableRow key={i}>{columns.map((c) =>
        <TableCell key={c}>{Array.isArray(r[c]) ? (r[c] as unknown[]).join(', ') : String(r[c] ?? '')}</TableCell>)}</TableRow>)}</TableBody>
    </Table>
  )
  const sources = report.Sources ?? []
  const assumptions = report.Assumptions ?? []
  return (
    <Box data-testid="readiness" sx={{ mt: 2 }}>
      <Alert severity={report.Status === 'READY' ? 'success' : 'error'} sx={{ mb: 1 }}>
        {t(report.Status === 'READY' ? 'ui.render_readiness_report.83046a7eb880' : 'ui.render_readiness_report.58708ef07aaf')}</Alert>
      {(report.Errors ?? []).length > 0 && (
        <Box component="ul" sx={{ mt: 0, pl: 3 }}>{report.Errors!.map((e, i) => <Typography key={i} component="li" variant="body2">{localize(e)}</Typography>)}</Box>
      )}
      {(report.Warnings ?? []).map((w, i) => <Typography key={i} variant="body2" color="text.secondary">{t('ui.render_readiness_report.4f8744d1dc3a', { p0: localize(w) })}</Typography>)}
      {sources.length > 0 && <>
        <Typography sx={{ fontWeight: 600, mt: 2 }}>{t('ui.render_readiness_report.2271a9da1e2f').replaceAll('**', '')}</Typography>
        {table(sources, ['Dataset', 'Rows', 'Columns', 'Classification', 'Version'].filter((c) => c in sources[0]))}
      </>}
      {assumptions.length > 0 && <>
        <Typography sx={{ fontWeight: 600 }}>{t('ui.render_readiness_report.82be97b2a77c').replaceAll('**', '')}</Typography>
        {table(assumptions, Object.keys(assumptions[0]))}
      </>}
      {showTechnical && report.Explicit_Configuration && (
        <Accordion disableGutters variant="outlined">
          <AccordionSummary expandIcon={<ExpandMoreIcon />}>{t('ui.render_readiness_report.05fa93f3271e')}</AccordionSummary>
          <AccordionDetails><Box component="pre" sx={{ m: 0, fontSize: 12, overflow: 'auto', maxHeight: 320 }}>
            {JSON.stringify(report.Explicit_Configuration, null, 2)}</Box></AccordionDetails>
        </Accordion>
      )}
      {(report.Unavailable_Capabilities ?? []).length > 0 && (
        <Typography variant="caption" color="text.secondary" component="div" sx={{ mt: 1 }}>
          {localize('Unavailable capabilities: ')}{report.Unavailable_Capabilities!.join(', ')}</Typography>
      )}
    </Box>
  )
}

type Assumptions = {
  quantity_unit: string; use_priority: boolean; planning_priority: number; use_factor: boolean; uniform_factor: number
  workload_unit: string; zero_inventory: boolean; zero_backlog: boolean; no_receipts: boolean
  capacity_calibration: boolean; target_utilization: number
}

/** Upload, map, check and run user CSVs (Streamlit _user_csv_upload_workflow). */
function UploadWorkflow({ showTechnical }: { showTechnical: boolean }) {
  const { t, code, localize } = useLabels()
  const [format, setFormat] = useState<DemandFormat>('WEEKLY')
  const schema = useDataSchema(format)
  const [overrides, setOverrides] = useState<Record<string, Record<string, string>>>({})
  const [provenance, setProvenance] = useState<Record<string, string>>({})
  const [eligibility, setEligibility] = useState<Record<string, '' | 'q' | 'x'>>({})
  const [alreadyQualified, setAlreadyQualified] = useState(false)
  const [complete, setComplete] = useState(false)
  const [start, setStart] = useState<string | null>(null)
  const [end, setEnd] = useState<string | null>(null)
  const [interpretation, setInterpretation] = useState<DataForm['interpretation']>('USER_PROVIDED_PLAN')
  const [version, setVersion] = useState('web-user-upload-v1')
  const [step, setStep] = useState(0)
  const [surge, setSurge] = useState(10)
  const [disruption, setDisruption] = useState(20)
  const [plants, setPlants] = useState<string[] | null>(null)
  const [lost, setLost] = useState(0)
  const [assume, setAssume] = useState<Assumptions>({ quantity_unit: '', use_priority: false, planning_priority: 2, use_factor: false,
    uniform_factor: 1, workload_unit: 'EqWU', zero_inventory: false, zero_backlog: false, no_receipts: false,
    capacity_calibration: false, target_utilization: 0.75 })
  const action = useCheckAndRun()

  const datasets = schema.data?.datasets ?? []
  const uploads = Object.fromEntries((schema.data?.uploads ?? []).map((u) => [u.dataset, u]))
  const linesMode = Boolean(uploads.lines)
  const used = datasets.filter((d) => uploads[d.id] && !(linesMode && d.replaced_by_lines))
  const mappingFor = (d: DatasetDef) => {
    const upload = uploads[d.id]
    const out: Record<string, string> = {}
    for (const field of [...d.required, ...d.optional]) {
      const value = overrides[`${d.id}:${upload.name}`]?.[field] ?? upload.suggested[field] ?? ''
      if (value && upload.columns.includes(value)) out[field] = value
    }
    return out
  }
  const mappings = Object.fromEntries(used.map((d) => [d.id, mappingFor(d)]))
  const signature = (schema.data?.uploads ?? []).map((u) => `${u.dataset}:${u.name}:${u.rows}`).join('|')
  const inspection = useInspection(format, { demand: mappings.demand ?? {}, plants: mappings.plants ?? {} }, signature)
  const statuses = inspection.data?.status_values ?? []
  const plantChoices = inspection.data?.plants ?? []
  const chosenPlants = (plants ?? plantChoices.slice(0, 1)).filter((p) => plantChoices.includes(p))
  const required = datasets.filter((d) => d.group === 'required')
  const done = required.filter((d) => uploads[d.id]).length

  const form = (): DataForm => ({
    demand_format: format, mappings, provenance,
    status_eligibility: Object.fromEntries(Object.entries(eligibility).filter(([s, v]) => v && statuses.includes(s)).map(([s, v]) => [s, v === 'q'])),
    already_qualified: alreadyQualified, source_is_complete: complete,
    start_week: start ?? inspection.data?.horizon[0] ?? '', end_week: end ?? inspection.data?.horizon[1] ?? '',
    interpretation, assumption_version: version, quantity_step: step, surge_pct: surge, disruption_pct: disruption,
    disrupted_plants: chosenPlants, lost_sales_pct: lost, assumptions: assume,
  })
  const setAssumption = <K extends keyof Assumptions>(key: K, value: Assumptions[K]) => setAssume((a) => ({ ...a, [key]: value }))
  const check = (key: keyof Assumptions, label: string, disabled = false) => (
    <FormControlLabel control={<Checkbox checked={Boolean(assume[key]) && !disabled} disabled={disabled}
      onChange={(e) => setAssumption(key, e.target.checked as never)} />} label={label} />
  )
  const groups: [DatasetDef['group'], string][] = [['optional', t('shell.data.optional_files', { n: datasets.filter((d) => d.group === 'optional').length })],
    ['enterprise', t('shell.data.enterprise_files', { n: datasets.filter((d) => d.group === 'enterprise').length })]]
  const slots = (group: DatasetDef['group']) => (
    <Grid container spacing={1.5}>
      {datasets.filter((d) => d.group === group).map((d) => (
        <Grid key={d.id} size={{ xs: 12, md: 6 }}><UploadSlot def={d} upload={uploads[d.id]} format={format} disabled={linesMode && d.replaced_by_lines} /></Grid>
      ))}
    </Grid>
  )

  return (
    <Paper sx={{ p: { xs: 2, md: 3 } }} data-testid="upload-workflow">
      <Typography variant="h3" component="h2">{t('ui.user_csv_upload_workflow.9cc5634cda5d')}</Typography>
      <Typography variant="body2" color="text.secondary">{t('ui.user_csv_upload_workflow.7f92cfa151a3')}</Typography>

      <Step n={1} title={t('shell.data.step_format')} />
      <ToggleButtonGroup exclusive size="small" value={format} aria-label={t('ui.user_csv_upload_workflow.b95a1f51b901')}
        onChange={(_e, v) => { if (v) setFormat(v) }}>
        {(['WEEKLY', 'ORDER_LINES'] as const).map((f) => <ToggleButton key={f} value={f}>{code(f)}</ToggleButton>)}
      </ToggleButtonGroup>

      <Step n={2} title={t('shell.data.step_upload')} />
      <Typography variant="body2" sx={{ mb: 1 }}>{t('ui.user_csv_upload_workflow.2098ebab834b').replaceAll('**', '')}</Typography>
      <Alert severity="info" sx={{ mb: 1.5 }} data-testid="privacy-notice">{t('shell.data.ai_notice')}</Alert>
      {schema.data && <Typography variant="caption" color="text.secondary" component="div" sx={{ mb: 1.5 }}>
        {t('web.data.limits', { file: schema.data.max_file_mb, total: schema.data.max_session_mb })}</Typography>}
      <Accordion disableGutters variant="outlined" sx={{ mb: 1.5 }}>
        <AccordionSummary expandIcon={<ExpandMoreIcon />}><DownloadIcon fontSize="small" sx={{ mr: 1 }} />{t('ui.user_csv_upload_workflow.02d310afbef5')}</AccordionSummary>
        <AccordionDetails>
          <Grid container spacing={1}>{datasets.filter((d) => d.template).map((d) => (
            <Grid key={d.id} size={{ xs: 12, sm: 6, md: 4 }}>
              <Link href={apiUrl(`/api/data/templates/${d.id}`)} download={`${d.id}.csv`}>{t('ui.user_csv_upload_workflow.6fa9e12bf7fc', { p0: localize(d.label) })}</Link>
            </Grid>))}</Grid>
        </AccordionDetails>
      </Accordion>
      <Typography variant="body2" sx={{ mb: 0.5 }}>{t('shell.data.required_progress', { done, total: required.length })}</Typography>
      <LinearProgress variant="determinate" value={required.length ? (done / required.length) * 100 : 0} sx={{ mb: 1.5 }} />
      {slots('required')}
      {groups.map(([group, label]) => (
        <Accordion key={group} disableGutters variant="outlined" sx={{ mt: 1.5 }} defaultExpanded={group === 'enterprise' && linesMode}>
          <AccordionSummary expandIcon={<ExpandMoreIcon />}>{label}</AccordionSummary>
          <AccordionDetails>
            {group === 'enterprise' && <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>{t('upload.lines.intro')}</Typography>}
            {slots(group)}
          </AccordionDetails>
        </Accordion>
      ))}

      <Step n={3} title={t('shell.data.step_settings')} />
      <Typography sx={{ fontWeight: 600 }}>{t('ui.user_csv_upload_workflow.6ef555493380').replace(/^#+\s*/, '')}</Typography>
      {used.length === 0 && <Typography variant="body2" color="text.secondary">{t('web.data.no_uploads')}</Typography>}
      {used.map((d) => {
        const upload = uploads[d.id]
        const key = `${d.id}:${upload.name}`
        return (
          <Accordion key={d.id} disableGutters variant="outlined" sx={{ mt: 1 }}>
            <AccordionSummary expandIcon={<ExpandMoreIcon />}>
              {t('ui.render_column_mapping.1aa8bdd83602', { p0: localize(d.label), p1: upload.rows })}
              {d.required.some((f) => !mappings[d.id][f]) && <Chip size="small" color="warning" label={t('web.data.mapping_missing')} sx={{ ml: 1 }} />}
            </AccordionSummary>
            <AccordionDetails>
              <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>{t('ui.render_column_mapping.1f745027bf3c')}</Typography>
              <Grid container spacing={1.5}>
                <Grid size={{ xs: 12, md: 4 }}>
                  <TextField select fullWidth size="small" label={t('ui.render_column_mapping.168dc92a7edb')}
                    helperText={t('ui.render_column_mapping.3e1ff823b2c1')} value={provenance[d.id] ?? 'USER_PROVIDED'}
                    onChange={(e) => setProvenance((p) => ({ ...p, [d.id]: e.target.value }))}>
                    {PROVENANCE.map((p) => <MenuItem key={p} value={p}>{localize(p)}</MenuItem>)}
                  </TextField>
                </Grid>
                {[...d.required, ...d.optional].map((field) => (
                  <Grid key={field} size={{ xs: 12, sm: 6, md: 4 }}>
                    <TextField select fullWidth size="small" label={t('ui.render_column_mapping.380e3dbd6730', { p0: field, p1: d.required.includes(field) ? ' *' : '' })}
                      value={mappings[d.id][field] ?? ''}
                      onChange={(e) => setOverrides((o) => ({ ...o, [key]: { ...o[key], [field]: e.target.value } }))}>
                      <MenuItem value="">{localize(NOT_PROVIDED)}</MenuItem>
                      {upload.columns.map((c) => <MenuItem key={c} value={c}>{c}</MenuItem>)}
                    </TextField>
                  </Grid>
                ))}
              </Grid>
            </AccordionDetails>
          </Accordion>
        )
      })}
      {statuses.length > 0 && (
        <Box sx={{ mt: 2 }} data-testid="status-eligibility">
          <Typography sx={{ fontWeight: 600 }}>{t('ui.user_csv_upload_workflow.b5718aaa4a47').replace(/^#+\s*/, '')}</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>{t('ui.user_csv_upload_workflow.74f27912d7a7')}</Typography>
          <Grid container spacing={1.5}>{statuses.map((s) => (
            <Grid key={s} size={{ xs: 12, sm: 6, md: 4 }}>
              <TextField select fullWidth size="small" label={t('ui.user_csv_upload_workflow.7f61c6cb867b', { p0: s })} value={eligibility[s] ?? ''}
                onChange={(e) => setEligibility((v) => ({ ...v, [s]: e.target.value as '' | 'q' | 'x' }))}>
                <MenuItem value="">{localize('Choose…')}</MenuItem>
                <MenuItem value="q">{localize('Qualified')}</MenuItem>
                <MenuItem value="x">{localize('Excluded')}</MenuItem>
              </TextField>
            </Grid>))}</Grid>
        </Box>
      )}
      {statuses.length === 0 && format === 'WEEKLY' && uploads.demand && (
        <FormControlLabel sx={{ mt: 1 }} control={<Checkbox checked={alreadyQualified} onChange={(e) => setAlreadyQualified(e.target.checked)} />}
          label={t('ui.user_csv_upload_workflow.49d6ae885be6')} />
      )}
      {format === 'ORDER_LINES' && uploads.demand && (
        <Box sx={{ mt: 1 }}>
          <FormControlLabel control={<Checkbox checked={complete} onChange={(e) => setComplete(e.target.checked)} />}
            label={t('ui.user_csv_upload_workflow.2982f08bede9')} />
          <Typography variant="caption" color="text.secondary" component="div" sx={{ ml: 4 }}>{t('ui.user_csv_upload_workflow.12ba9cf2e711')}</Typography>
        </Box>
      )}

      <Typography sx={{ fontWeight: 600, mt: 2, mb: 1.5 }}>{t('ui.user_csv_upload_workflow.7cf9fcf017be').replace(/^#+\s*/, '')}</Typography>
      <Grid container spacing={2}>
        <Grid size={{ xs: 12, sm: 6, md: 4 }}>
          <TextField fullWidth size="small" type="date" label={t('ui.user_csv_upload_workflow.3e0fd01065a6')} helperText={t('planning.help.date_start')}
            value={start ?? inspection.data?.horizon[0] ?? ''} onChange={(e) => setStart(e.target.value)} slotProps={{ inputLabel: { shrink: true } }} />
        </Grid>
        <Grid size={{ xs: 12, sm: 6, md: 4 }}>
          <TextField fullWidth size="small" type="date" label={t('ui.user_csv_upload_workflow.c2e1866609b6')} helperText={t('planning.help.date_end')}
            value={end ?? inspection.data?.horizon[1] ?? ''} onChange={(e) => setEnd(e.target.value)} slotProps={{ inputLabel: { shrink: true } }} />
        </Grid>
        <Grid size={{ xs: 12, md: 4 }}>
          <TextField select fullWidth size="small" label={t('ui.user_csv_upload_workflow.f1b413244e48')} helperText={t('planning.help.demand_basis')}
            value={interpretation} onChange={(e) => setInterpretation(e.target.value as DataForm['interpretation'])}>
            {(['USER_PROVIDED_PLAN', 'RETROSPECTIVE'] as const).map((v) => <MenuItem key={v} value={v}>{code(v)}</MenuItem>)}
          </TextField>
        </Grid>
        <Grid size={{ xs: 12, md: 4 }}>
          <TextField fullWidth size="small" label={t('ui.user_csv_upload_workflow.838b1873c8ea')} helperText={t('planning.help.assumption_version')}
            value={version} onChange={(e) => setVersion(e.target.value)} slotProps={{ htmlInput: { maxLength: 120 } }} />
        </Grid>
        <Grid size={{ xs: 12, sm: 6, md: 4 }}>
          <TextField fullWidth size="small" type="number" label={t('ui.user_csv_upload_workflow.b0fa4241919e')} helperText={t('planning.help.quantity_step')}
            value={step} onChange={(e) => setStep(Math.max(0, Number(e.target.value)))} slotProps={{ htmlInput: { min: 0, step: 1 } }} />
        </Grid>
        <Grid size={{ xs: 12, sm: 6, md: 4 }}>
          <TextField fullWidth size="small" type="number" label={t('ui.user_csv_upload_workflow.363490b8991e')} helperText={t('planning.help.surge')}
            value={surge} onChange={(e) => setSurge(Math.max(-100, Number(e.target.value)))} slotProps={{ htmlInput: { min: -100, step: 1 } }} />
        </Grid>
        <Grid size={{ xs: 12, sm: 6, md: 4 }}>
          <TextField fullWidth size="small" type="number" label={t('ui.user_csv_upload_workflow.8571395c8005')} helperText={t('planning.help.disruption')}
            value={disruption} onChange={(e) => setDisruption(Math.min(100, Math.max(0, Number(e.target.value))))} slotProps={{ htmlInput: { min: 0, max: 100, step: 1 } }} />
        </Grid>
        <Grid size={{ xs: 12, sm: 6, md: 4 }}>
          <FormControl fullWidth size="small">
            <InputLabel id="data-plants">{t('ui.user_csv_upload_workflow.955fc3a56a5a')}</InputLabel>
            <Select labelId="data-plants" multiple value={chosenPlants} input={<OutlinedInput label={t('ui.user_csv_upload_workflow.955fc3a56a5a')} />}
              onChange={(e) => setPlants(typeof e.target.value === 'string' ? e.target.value.split(',') : e.target.value)}>
              {plantChoices.map((p) => <MenuItem key={p} value={p}>{p}</MenuItem>)}
            </Select>
            <Typography variant="caption" color="text.secondary" sx={{ mt: 0.5, mx: 1.75 }}>{t('planning.help.plants')}</Typography>
          </FormControl>
        </Grid>
        <Grid size={{ xs: 12, sm: 6, md: 4 }}>
          <TextField fullWidth size="small" type="number" label={t('live.lost_pct')} helperText={t('planning.help.lost_sales_pct')}
            value={lost} onChange={(e) => setLost(Math.min(100, Math.max(0, Number(e.target.value))))} slotProps={{ htmlInput: { min: 0, max: 100, step: 5 } }} />
        </Grid>
      </Grid>

      <Accordion disableGutters variant="outlined" sx={{ mt: 2 }}>
        <AccordionSummary expandIcon={<ExpandMoreIcon />}>{t('ui.user_csv_upload_workflow.53f5e4818535')}</AccordionSummary>
        <AccordionDetails>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>{t('ui.user_csv_upload_workflow.984844251384')}</Typography>
          <Grid container spacing={2}>
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField fullWidth size="small" label={t('ui.user_csv_upload_workflow.52a08ee9a085')} helperText={t('planning.help.quantity_unit')}
                value={assume.quantity_unit} onChange={(e) => setAssumption('quantity_unit', e.target.value)} />
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField select fullWidth size="small" label={t('ui.user_csv_upload_workflow.c7bb626a504f')} helperText={t('planning.help.priority')}
                value={assume.planning_priority} onChange={(e) => setAssumption('planning_priority', Number(e.target.value))}>
                {[1, 2, 3].map((p) => <MenuItem key={p} value={p}>{p}</MenuItem>)}
              </TextField>
            </Grid>
          </Grid>
          <Stack sx={{ mt: 1 }}>
            {check('use_priority', t('ui.user_csv_upload_workflow.350885b217bf'))}
            {linesMode && <Typography variant="caption" color="text.secondary">{t('upload.lines.options_disabled')}</Typography>}
            {check('use_factor', t('ui.user_csv_upload_workflow.0d92b4c13ed0'), linesMode)}
          </Stack>
          <Grid container spacing={2} sx={{ my: 0.5 }}>
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField fullWidth size="small" type="number" label={t('ui.user_csv_upload_workflow.540c922746b5')} helperText={t('planning.help.factor')}
                value={assume.uniform_factor} onChange={(e) => setAssumption('uniform_factor', Number(e.target.value))} slotProps={{ htmlInput: { min: 0.000001, step: 0.25 } }} />
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField fullWidth size="small" label={t('ui.user_csv_upload_workflow.2cfdc8a6fe8f')} helperText={t('planning.help.workload_unit')}
                value={assume.workload_unit} onChange={(e) => setAssumption('workload_unit', e.target.value)} />
            </Grid>
          </Grid>
          <Stack>
            {check('zero_inventory', t('ui.user_csv_upload_workflow.92ca2fc427c4'))}
            {check('zero_backlog', t('ui.user_csv_upload_workflow.99caf326c4ba'))}
            {check('no_receipts', t('ui.user_csv_upload_workflow.c67ea6e1d864'))}
            {check('capacity_calibration', t('ui.user_csv_upload_workflow.e10917b8fa24'), linesMode)}
          </Stack>
          <TextField size="small" type="number" sx={{ mt: 1, maxWidth: 320 }} label={t('ui.user_csv_upload_workflow.a73f263428d9')} helperText={t('planning.help.capacity_target')}
            value={assume.target_utilization} onChange={(e) => setAssumption('target_utilization', Number(e.target.value))} slotProps={{ htmlInput: { min: 0.01, max: 1, step: 0.05 } }} />
        </AccordionDetails>
      </Accordion>

      <Step n={4} title={t('shell.data.step_run')} />
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5}>
        <Button variant="contained" startIcon={<PlayArrowIcon />} disabled={action.isPending}
          onClick={() => action.mutate({ form: form(), run: true })}>{t('ui.user_csv_upload_workflow.6e3fe7846156')}</Button>
        <Button variant="outlined" startIcon={<RuleIcon />} disabled={action.isPending}
          onClick={() => action.mutate({ form: form(), run: false })}>{t('ui.user_csv_upload_workflow.9e85075f0c01')}</Button>
      </Stack>
      {action.isPending && <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center', mt: 2 }} role="status">
        <LinearProgress sx={{ flex: 1 }} /><Typography variant="body2">{t('web.data.running')}</Typography></Stack>}
      {action.isError && <Alert severity="error" sx={{ mt: 2 }}>{t('ui.user_csv_upload_workflow.528c97a07ea8', {
        p0: action.error instanceof ApiError ? action.error.code : String(action.error) })}</Alert>}
      {action.data?.ran && (
        <Alert severity="success" sx={{ mt: 2 }} action={<Button component={RouterLink} to="/overview" color="inherit" size="small">{t('web.data.open_overview')}</Button>}>
          {t('ui.user_csv_upload_workflow.126182d571c2')}</Alert>
      )}
      {action.data && action.variables?.run && !action.data.ran && (
        <Alert severity="warning" sx={{ mt: 2 }}>{t('ui.user_csv_upload_workflow.9c7c07f5dd1a')}</Alert>
      )}
      {action.data && <Report report={action.data.report} showTechnical={showTechnical} />}
    </Paper>
  )
}

/** Data page (Streamlit _data_page): demo plans, the active run's downloads, and bring-your-own CSVs. */
const SECTIONS: readonly ViewSection[] = [
  { id: 'technical', label: 'web.ia.section.data.technical', defaultVisible: false },
]
export default function DataPage() {
  const { t } = useLabels()
  const [workflow, setWorkflow] = useUrlTab('source', ['demo', 'upload'])
  const prefs = useViewPreferences('data', SECTIONS)
  return (
    <Box component="section" aria-labelledby="page-data">
      <PageHeader id="page-data" title={t('web.ia.data_quality')} subtitle={t('web.data.subtitle')}
        aside={<CustomizeView sections={SECTIONS} values={prefs.values} onChange={prefs.change} onReset={prefs.reset} />} />
      <Tabs value={workflow} onChange={(_, value: typeof workflow) => setWorkflow(value)} sx={{ mb: 2, borderBottom: 1, borderColor: 'divider', '& .MuiTab-root': { minHeight: 44 } }}>
        <Tab value="demo" label={t('web.data.demo_workflow')} />
        <Tab value="upload" label={t('web.data.upload_workflow')} />
      </Tabs>
      {workflow === 'demo' ? <DemoAndOutputs showTechnical={prefs.visible('technical')} />
        : <UploadWorkflow showTechnical={prefs.visible('technical')} />}
    </Box>
  )
}
