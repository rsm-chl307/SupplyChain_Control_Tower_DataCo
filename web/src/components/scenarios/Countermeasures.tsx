import AddIcon from '@mui/icons-material/Add'
import PlayArrowIcon from '@mui/icons-material/PlayArrow'
import RestartAltIcon from '@mui/icons-material/RestartAlt'
import {
  Alert, Box, Button, Chip, FormControl, InputLabel, List, ListItem, ListItemText, MenuItem, OutlinedInput, Select, Skeleton,
  Snackbar, Stack, Tab, Table, TableBody, TableCell, TableHead, TableRow, Tabs, TextField, ToggleButton, ToggleButtonGroup, Typography,
} from '@mui/material'
import { useState } from 'react'
import { Link as RouterLink } from 'react-router-dom'
import { ApiError } from '../../api/client'
import {
  useCountermeasureAction, useCountermeasurePanel, type CmComparisonRow, type CmPanel, type LeverKind, type LeverRequest,
} from '../../api/pages'
import { formatQuantity } from '../../lib/format'
import { useLabels } from '../../lib/labels'

const KINDS: LeverKind[] = ['Extra_Line_Hours', 'Extra_Plant_Capacity', 'PO_Arrival_Changes', 'Priority_Changes']

/** countermeasure_views._format: rates in % (changes in pp), quantities with one decimal. */
function cell(value: number, kind: 'rate' | 'qty', change = false): string {
  if (kind === 'rate') return change ? `${value >= 0 ? '+' : ''}${(value * 100).toFixed(1)} pp` : `${(value * 100).toFixed(1)}%`
  const text = value.toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 })
  return change && value >= 0 ? `+${text}` : text
}

function WeeksSelect({ weeks, value, onChange, label }: { weeks: string[]; value: string[]; onChange: (v: string[]) => void; label: string }) {
  return (
    <FormControl size="small" sx={{ minWidth: 240 }}>
      <InputLabel id="cm-weeks">{label}</InputLabel>
      <Select labelId="cm-weeks" multiple value={value} input={<OutlinedInput label={label} />}
        onChange={(e) => onChange(typeof e.target.value === 'string' ? e.target.value.split(',') : e.target.value)}
        renderValue={(v) => <Stack direction="row" spacing={0.5} useFlexGap sx={{ flexWrap: 'wrap' }}>{v.map((w) => <Chip key={w} size="small" label={w} />)}</Stack>}>
        {weeks.map((w) => <MenuItem key={w} value={w}>{w}</MenuItem>)}
      </Select>
    </FormControl>
  )
}

function LeverForms({ panel, onAdd, busy }: { panel: CmPanel; onAdd: (lever: LeverRequest) => void; busy: boolean }) {
  const { t } = useLabels()
  const [tab, setTab] = useState(0)
  const [line, setLine] = useState(panel.lines[0]?.id ?? '')
  const [plant, setPlant] = useState(panel.plants[0] ?? '')
  const [weeks, setWeeks] = useState<string[]>([])
  const [hours, setHours] = useState(8)
  const [capacity, setCapacity] = useState(10)
  const [po, setPo] = useState(panel.pos[0]?.po ?? '')
  const chosenPo = panel.pos.find((p) => p.po === po)
  const [newWeek, setNewWeek] = useState('')
  const earlier = chosenPo?.earlier ?? []
  const week = earlier.includes(newWeek) ? newWeek : earlier[0] ?? ''
  const [product, setProduct] = useState(panel.products[0]?.id ?? '')
  const [priority, setPriority] = useState(3)
  const base = panel.base

  return (
    <Box>
      <Tabs value={tab} onChange={(_e, v) => setTab(v)} sx={{ mb: 2 }}>
        <Tab label={t('cm.tab.capacity')} /><Tab label={t('cm.tab.po')} /><Tab label={t('cm.tab.priority')} />
      </Tabs>
      {tab === 0 && (panel.line_model ? (
        <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} sx={{ alignItems: { md: 'center' } }}>
          <FormControl size="small" sx={{ minWidth: 260 }}>
            <InputLabel id="cm-line">{t('cm.line')}</InputLabel>
            <Select labelId="cm-line" label={t('cm.line')} value={line} onChange={(e) => setLine(String(e.target.value))}>
              {panel.lines.map((l) => <MenuItem key={l.id} value={l.id}>{l.name}</MenuItem>)}
            </Select>
          </FormControl>
          <WeeksSelect weeks={panel.weeks} value={weeks} onChange={setWeeks} label={t('cm.weeks')} />
          <TextField size="small" type="number" label={t('cm.hours')} helperText={t('cm.hours_help')} value={hours}
            slotProps={{ htmlInput: { min: 1, max: panel.max_week_hours, step: 1 } }} onChange={(e) => setHours(Number(e.target.value))} />
          <Button variant="outlined" startIcon={<AddIcon />} disabled={busy || weeks.length === 0 || !(hours >= 1 && hours <= panel.max_week_hours)}
            onClick={() => onAdd({ base, kind: 'Extra_Line_Hours', line, weeks, hours })}>{t('cm.add')}</Button>
        </Stack>
      ) : (
        <>
          <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} sx={{ alignItems: { md: 'center' } }}>
            <FormControl size="small" sx={{ minWidth: 160 }}>
              <InputLabel id="cm-plant">{t('cm.plant')}</InputLabel>
              <Select labelId="cm-plant" label={t('cm.plant')} value={plant} onChange={(e) => setPlant(String(e.target.value))}>
                {panel.plants.map((p) => <MenuItem key={p} value={p}>{p}</MenuItem>)}
              </Select>
            </FormControl>
            <WeeksSelect weeks={panel.weeks} value={weeks} onChange={setWeeks} label={t('cm.weeks')} />
            <TextField size="small" type="number" label={t('cm.capacity')} helperText={t('cm.capacity_help')} value={capacity}
              slotProps={{ htmlInput: { min: 0.1, step: 10 } }} onChange={(e) => setCapacity(Number(e.target.value))} />
            <Button variant="outlined" startIcon={<AddIcon />} disabled={busy || weeks.length === 0 || !(capacity >= 0.1)}
              onClick={() => onAdd({ base, kind: 'Extra_Plant_Capacity', plant, weeks, capacity })}>{t('cm.add')}</Button>
          </Stack>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>{t('cm.assumed_obtainable')}</Typography>
        </>
      ))}
      {tab === 1 && (panel.pos.length === 0 ? <Alert severity="info">{t('cm.po_unavailable')}</Alert> : (
        <>
          <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} sx={{ alignItems: { md: 'center' } }}>
            <FormControl size="small" sx={{ minWidth: 420 }}>
              <InputLabel id="cm-po">{t('cm.po')}</InputLabel>
              <Select labelId="cm-po" label={t('cm.po')} value={po} onChange={(e) => setPo(String(e.target.value))}>
                {panel.pos.map((p) => <MenuItem key={p.po} value={p.po}>{t('cm.po_option', { po: p.po, material: p.material, plant: p.plant,
                  week: p.week, qty: formatQuantity(Math.round(p.qty)) })}</MenuItem>)}
              </Select>
            </FormControl>
            {earlier.length > 0 && (
              <FormControl size="small" sx={{ minWidth: 180 }}>
                <InputLabel id="cm-new-week">{t('cm.new_week')}</InputLabel>
                <Select labelId="cm-new-week" label={t('cm.new_week')} value={week} onChange={(e) => setNewWeek(String(e.target.value))}>
                  {earlier.map((w) => <MenuItem key={w} value={w}>{w}</MenuItem>)}
                </Select>
              </FormControl>
            )}
            <Button variant="outlined" startIcon={<AddIcon />} disabled={busy || !week}
              onClick={() => onAdd({ base, kind: 'PO_Arrival_Changes', po, week })}>{t('cm.add')}</Button>
          </Stack>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>{t('cm.assumed_supplier')}</Typography>
          {earlier.length === 0 && <Alert severity="info" sx={{ mt: 1 }}>{t('cm.po_first_week')}</Alert>}
        </>
      ))}
      {tab === 2 && (
        <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} sx={{ alignItems: { md: 'center' } }}>
          <FormControl size="small" sx={{ minWidth: 320 }}>
            <InputLabel id="cm-product">{t('cm.product')}</InputLabel>
            <Select labelId="cm-product" label={t('cm.product')} value={product} onChange={(e) => setProduct(String(e.target.value))}>
              {panel.products.map((p) => <MenuItem key={p.id} value={p.id}>{`${p.name} · ${t('cm.priority_now', { p: p.priority })}`}</MenuItem>)}
            </Select>
          </FormControl>
          <Box>
            <Typography variant="body2" color="text.secondary" id="cm-priority">{t('cm.priority')}</Typography>
            <ToggleButtonGroup exclusive size="small" value={priority} aria-labelledby="cm-priority"
              onChange={(_e, v) => { if (v !== null) setPriority(Number(v)) }}>
              {[1, 2, 3].map((p) => <ToggleButton key={p} value={p}>{p}</ToggleButton>)}
            </ToggleButtonGroup>
          </Box>
          <Button variant="outlined" startIcon={<AddIcon />} disabled={busy}
            onClick={() => onAdd({ base, kind: 'Priority_Changes', product, priority })}>{t('cm.add')}</Button>
          <Typography variant="body2" color="text.secondary">{t('cm.priority_help')}</Typography>
        </Stack>
      )}
    </Box>
  )
}

function Comparison({ rows }: { rows: CmComparisonRow[] }) {
  const { t } = useLabels()
  const label = (metric: string) => (metric.startsWith('cause:')
    ? t('cm.metric.cause', { cause: t(`cause.${metric.slice(6)}`) }) : t(`cm.metric.${metric}`))
  return (
    <Table size="small" aria-label={t('cm.col.metric')}>
      <TableHead><TableRow>{['metric', 'without', 'with', 'change'].map((c) =>
        <TableCell key={c} align={c === 'metric' ? 'left' : 'right'} sx={{ fontWeight: 600 }}>{t(`cm.col.${c}`)}</TableCell>)}</TableRow></TableHead>
      <TableBody>
        {rows.map((r) => (
          <TableRow key={r.Metric}>
            <TableCell>{label(r.Metric)}</TableCell>
            <TableCell align="right">{cell(r.Without, r.Kind)}</TableCell>
            <TableCell align="right">{cell(r.With, r.Kind)}</TableCell>
            <TableCell align="right">{cell(r.Change, r.Kind, true)}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

/** Countermeasure simulation (Streamlit countermeasure_views.render_panel): collect levers, run, compare. */
export default function Countermeasures() {
  const { t, scenario } = useLabels()
  const [chosenBase, setChosenBase] = useState<string | null>(null)
  const view = useCountermeasurePanel(chosenBase)
  const action = useCountermeasureAction()
  const [error, setError] = useState<string | null>(null)
  const [done, setDone] = useState(false)
  const panel = view.data
  if (!panel) return <Skeleton variant="rounded" height={240} />
  if (!panel.available) return <Alert severity="info">{t('cm.no_source')}</Alert>

  const fail = (e: Error) => setError(e instanceof ApiError && e.code.startsWith('CM_') && t(`cm.err.${e.code.slice(3).toLowerCase()}`) !== `cm.err.${e.code.slice(3).toLowerCase()}`
    ? t(`cm.err.${e.code.slice(3).toLowerCase()}`, e.params) : t('web.cm.refused'))
  const run = (a: Parameters<typeof action.mutate>[0], after?: () => void) => {
    setError(null)
    action.mutate(a, { onError: fail, onSuccess: after })
  }
  const leverText = (kind: LeverKind, row: Record<string, string | number>) => {
    if (kind === 'Extra_Line_Hours') return t('cm.lever.line', { line: row.Name ?? row.Line_ID, week: row.Week, hours: row.Hours })
    if (kind === 'Extra_Plant_Capacity') return t('cm.lever.plant', { plant: row.Plant_ID, week: row.Week, capacity: row.Capacity })
    if (kind === 'PO_Arrival_Changes') return t('cm.lever.po', { po: row.PO_ID, week: row.New_Week })
    return t('cm.lever.priority', { product: row.Name ?? row.Product_ID, priority: row.Planning_Priority })
  }
  const count = panel.set.count

  return (
    <Box data-testid="countermeasures">
      <FormControl size="small" sx={{ minWidth: 260, mb: 2 }}>
        <InputLabel id="cm-base">{t('cm.base')}</InputLabel>
        <Select labelId="cm-base" label={t('cm.base')} value={panel.base} disabled={panel.locked}
          onChange={(e) => setChosenBase(String(e.target.value))}>
          {panel.bases.map((b) => <MenuItem key={b} value={b}>{scenario(b)}</MenuItem>)}
        </Select>
        <Typography variant="caption" color="text.secondary">{t('cm.base_help')}</Typography>
      </FormControl>
      <LeverForms key={panel.base} panel={panel} busy={action.isPending} onAdd={(lever) => run({ kind: 'add', lever })} />
      {error && <Alert severity="error" sx={{ mt: 2 }}>{error}</Alert>}

      <Typography sx={{ fontWeight: 600, mt: 3 }}>{t('cm.set_title', { n: count })}</Typography>
      {count === 0 ? <Typography variant="body2" color="text.secondary">{t('cm.set_empty')}</Typography> : (
        <List dense>
          {KINDS.flatMap((kind) => (panel.set.levers[kind] ?? []).map((row, index) => (
            <ListItem key={`${kind}-${index}`} secondaryAction={
              <Button size="small" disabled={action.isPending} onClick={() => run({ kind: 'remove', lever: kind, index })}>{t('cm.remove')}</Button>}>
              <ListItemText primary={leverText(kind, row)} />
            </ListItem>
          )))}
        </List>
      )}
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} sx={{ mt: 1 }}>
        <Button variant="contained" startIcon={<PlayArrowIcon />} disabled={count === 0 || action.isPending}
          onClick={() => run({ kind: 'run' }, () => setDone(true))}>
          {action.isPending && action.variables?.kind === 'run' ? t('cm.running') : t('cm.run', { scenario: scenario(panel.base) })}</Button>
        <Button variant="outlined" startIcon={<RestartAltIcon />} disabled={(count === 0 && !panel.comparison) || action.isPending}
          onClick={() => run({ kind: 'reset' })}>{t('cm.reset')}</Button>
      </Stack>

      {panel.comparison && (
        <Box sx={{ mt: 3 }} data-testid="cm-result">
          <Typography sx={{ fontWeight: 600, mb: 1 }}>{t('cm.result_title', { base: scenario(panel.base), target: scenario(panel.target) })}</Typography>
          <Comparison rows={panel.comparison} />
          <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>{t('cm.result_note')}</Typography>
          <Button component={RouterLink} to={`/overview?scenario=${encodeURIComponent(panel.target)}`} sx={{ mt: 1 }}>
            {t('web.cm.open_overview', { scenario: scenario(panel.target) })}</Button>
        </Box>
      )}
      <Snackbar open={done} autoHideDuration={4000} onClose={() => setDone(false)} message={t('cm.done')} />
    </Box>
  )
}
