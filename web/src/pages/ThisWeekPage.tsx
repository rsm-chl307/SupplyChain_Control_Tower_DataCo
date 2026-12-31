import DownloadIcon from '@mui/icons-material/Download'
import EventIcon from '@mui/icons-material/Event'
import {
  Alert, Box, Button, Checkbox, Chip, Skeleton, Stack, Table, TableBody, TableCell, TableContainer, TableHead, TableRow,
  Tab, Tabs, ToggleButton, ToggleButtonGroup, Typography,
} from '@mui/material'
import type { TFunction } from 'i18next'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import { useMarkDone, useThisWeek, type ActionGroup, type ActionRow } from '../api/pages'
import type { PlanSummary } from '../api/plan'
import PageHeader from '../components/PageHeader'
import ScenarioSwitch from '../components/ScenarioSwitch'
import { CustomizeView } from '../components/ViewPreferences'
import { useViewPreferences, type ViewSection } from '../lib/viewPreferences'
import { formatQuantity } from '../lib/format'
import { useLabels } from '../lib/labels'
import { columnsOf, exportCsv } from '../lib/actionCsv'
import { causeText } from '../lib/riskText'
import { useScenario } from '../lib/useScenario'
import { withReturn } from '../lib/contextLinks'

const NUMERIC = new Set(['Quantity', 'Hours_Used', 'Available_Hours', 'Lead_Time'])
const SECTIONS: readonly ViewSection[] = [
  { id: 'guidance', label: 'web.ia.section.thisweek.guidance', defaultVisible: true },
  { id: 'export', label: 'web.ia.section.thisweek.export', defaultVisible: true },
]

function cellText(column: string, row: ActionRow, t: TFunction): string {
  if (column === 'Cause') return causeText(row.Cause, t)
  const value = row[column]
  return typeof value === 'number' ? formatQuantity(value) : String(value ?? '')
}

function GroupTable({ group, scenario, onToggle, busy }: { group: ActionGroup; scenario: string; onToggle: (row: ActionRow, done: boolean) => void; busy: boolean }) {
  const { t } = useLabels()
  const location = useLocation()
  const from = `${location.pathname}${location.search}`
  const columns = columnsOf(group)
  const canInvestigate = group.group === 'short' || group.group === 'bottleneck'
  return (
    <TableContainer sx={{ maxHeight: 420 }}>
      <Table size="small" stickyHeader aria-label={t(`act.group.${group.group}`)}>
        <TableHead>
          <TableRow>
            <TableCell padding="checkbox">{t('act.col.Done')}</TableCell>
            {columns.map((c) => <TableCell key={c} align={NUMERIC.has(c) ? 'right' : 'left'}>{t(`act.col.${c}`)}</TableCell>)}
            {canInvestigate && <TableCell>{t('web.thisweek.investigate')}</TableCell>}
          </TableRow>
        </TableHead>
        <TableBody>
          {group.rows.map((row) => (
            <TableRow key={row.Item_ID} sx={row.Done ? { '& td': { color: 'text.disabled', textDecoration: 'line-through' } } : undefined}>
              <TableCell padding="checkbox">
                <Checkbox size="small" checked={row.Done} disabled={busy} onChange={(e) => onToggle(row, e.target.checked)}
                  slotProps={{ input: { 'aria-label': `${t('act.col.Done')} ${row.Item_ID}` } }} />
              </TableCell>
              {columns.map((c) => <TableCell key={c} align={NUMERIC.has(c) ? 'right' : 'left'}>{cellText(c, row, t)}</TableCell>)}
              {canInvestigate && <TableCell><Button size="small" component={Link}
                to={withReturn(`/investigation?scenario=${encodeURIComponent(scenario)}&plant=${encodeURIComponent(String(row.Plant ?? ''))}&week=${encodeURIComponent(String(row.First_Short_Week ?? row.Week ?? ''))}`, from)}>
                {t('web.thisweek.investigate')}</Button></TableCell>}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}

/** This week (Streamlit _this_week_page / action_views.render_this_week): the planner and buyer action list. */
export default function ThisWeekPage({ plan }: { plan: PlanSummary }) {
  const { t } = useLabels()
  const scenarios = plan.scenarios ?? []
  const [scenario, setScenario] = useScenario(scenarios)
  const [params, setParams] = useSearchParams()
  const window = Number(params.get('weeks')) || 4
  const setWindow = (n: number) => setParams((p) => { p.set('weeks', String(n)); return p }, { replace: true })
  const selectedGroup = params.get('group')
  const setSelectedGroup = (group: string) => setParams((p) => { p.set('group', group); return p })
  const prefs = useViewPreferences('thisweek', SECTIONS)
  const view = useThisWeek(scenario, window)
  const mark = useMarkDone(scenario)
  const data = view.data

  const download = () => {
    if (!data) return
    const blob = new Blob([exportCsv(data.groups, t)], { type: 'text/csv;charset=utf-8' })
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = `this_week_${scenario}.csv`
    link.click()
    URL.revokeObjectURL(link.href)
  }

  return (
    <Box component="section" aria-labelledby="page-thisweek">
      <PageHeader id="page-thisweek" title={t('shell.thisweek.title')} subtitle={t('shell.thisweek.subtitle')}
        aside={<Stack direction="row" sx={{ gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
          <ScenarioSwitch scenarios={scenarios} value={scenario} onChange={setScenario} />
          <CustomizeView sections={SECTIONS} values={prefs.values} onChange={prefs.change} onReset={prefs.reset} />
        </Stack>} />
      {view.isError && <Alert severity="error" sx={{ mb: 2 }}>{t('web.plan.failed')}</Alert>}
      {mark.isError && <Alert severity="error" sx={{ mb: 2 }}>{t('web.workspace.action_failed')}</Alert>}
      {!data && !view.isError ? <Skeleton variant="rounded" height={420} /> : data ? (
        <>
          <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} sx={{ mb: 1, alignItems: { md: 'flex-end' } }}>
            <Alert severity="info" icon={<EventIcon />} sx={{ flex: 1 }}>{t('act.this_week', { week: data.first_week })}</Alert>
            <Box>
              <Typography variant="body2" color="text.secondary" id="act-window" sx={{ mb: 0.5 }}>{t('act.window')}</Typography>
              <ToggleButtonGroup exclusive size="small" value={window} aria-labelledby="act-window"
                onChange={(_, v: number | null) => v && setWindow(v)}>
                {data.windows.map((n) => <ToggleButton key={n} value={n} sx={{ px: 2 }}>{t('act.window_option', { n })}</ToggleButton>)}
              </ToggleButtonGroup>
            </Box>
          </Stack>
          {prefs.visible('guidance') && <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>{t('act.done_note')}</Typography>}
          {!data.line_model && <Alert severity="info" sx={{ mb: 2 }}>{t('act.single_pool_note')}</Alert>}
          <Tabs value={data.groups.some((group) => group.group === selectedGroup) ? selectedGroup : data.groups[0]?.group ?? false}
            onChange={(_, value: string) => setSelectedGroup(value)} variant="scrollable" scrollButtons="auto"
            sx={{ mb: 2, borderBottom: 1, borderColor: 'divider', '& .MuiTab-root': { minHeight: 48 } }}>
            {data.groups.map((group) => <Tab key={group.group} value={group.group}
              label={<>{t(`act.group.${group.group}`)} <Chip size="small" sx={{ ml: 1 }} label={group.open} /></>} />)}
          </Tabs>
          {data.groups.filter((group) => group.group === (data.groups.some((item) => item.group === selectedGroup) ? selectedGroup : data.groups[0]?.group)).map((group) => (
            <Box key={group.group} sx={{ mb: 2 }}>
              <Typography component="h2" variant="h4" sx={{ mb: 0.5 }}>{t(`act.group.${group.group}`)} · {t('act.count', { n: group.count, open: group.open })}</Typography>
              <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>{t(`act.group.${group.group}.caption`, { n: window })}</Typography>
              {group.rows.length === 0 ? <Typography variant="body2" color="text.secondary">{t('act.empty')}</Typography> :
                <GroupTable group={group} scenario={scenario} busy={mark.isPending}
                  onToggle={(row, done) => mark.mutate({ group: group.group, item: row.Item_ID, done })} />}
            </Box>
          ))}
          {prefs.visible('export') && <Button variant="outlined" startIcon={<DownloadIcon />} onClick={download}>{t('act.export')}</Button>}
        </>
      ) : null}
    </Box>
  )
}
