import AddTaskIcon from '@mui/icons-material/AddTask'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import {
  Accordion, AccordionDetails, AccordionSummary, Alert, Box, Button, FormControl, InputLabel, MenuItem, Select, Skeleton, Snackbar, Stack, Tab, Tabs, Typography,
} from '@mui/material'
import { useTheme } from '@mui/material/styles'
import { useMemo, useState } from 'react'
import { Link as RouterLink, useLocation, useSearchParams } from 'react-router-dom'
import { useAddPullIn, useCountermeasurePanel, useMaterials, type ExpediteRow, type MaterialsView } from '../api/pages'
import type { PlanSummary, Row } from '../api/plan'
import Card from '../components/Card'
import EChart from '../components/charts/EChart'
import DataTable from '../components/DataTable'
import PageHeader from '../components/PageHeader'
import MetricHelp from '../components/MetricHelp'
import { OrderSchedule, RangeSwitch, SupplierOverview } from '../components/materials/SupplierSections'
import { Md } from '../components/risks/shared'
import { EnterpriseKpis } from '../components/overview/KpiTiles'
import ScenarioSwitch from '../components/ScenarioSwitch'
import { CustomizeView } from '../components/ViewPreferences'
import { useViewPreferences, type ViewSection } from '../lib/viewPreferences'
import { formatQuantity, shortWeek } from '../lib/format'
import { useLabels } from '../lib/labels'
import { useUrlTab } from '../lib/navigation'
import { useScenario } from '../lib/useScenario'
import { withReturn } from '../lib/contextLinks'

const ALL = '__all__'
const SECTIONS: readonly ViewSection[] = [
  { id: 'timeline', label: 'web.ia.section.materials.timeline', defaultVisible: true },
  { id: 'shortageTable', label: 'web.ia.section.materials.shortage_table', defaultVisible: false },
  { id: 'metrics', label: 'web.ia.section.materials.metrics', defaultVisible: false },
  { id: 'supplyDetails', label: 'web.ia.section.materials.supply_details', defaultVisible: false },
]
const LINES: [string, string][] = [['Requirement_Qty', 'ent.materials.requirement'], ['Available_Qty', 'ent.materials.available'],
  ['Ending_Stock', 'ent.materials.ending'], ['Safety_Stock', 'ent.materials.safety']]

function Timeline({ data, onKey }: { data: MaterialsView; onKey: (plant: string, material: string) => void }) {
  const { t } = useLabels()
  const theme = useTheme()
  const timeline = data.timeline!
  const rows = timeline.rows
  const option = useMemo(() => ({
    color: [theme.palette.primary.main, theme.palette.success.main, theme.palette.warning.main,
      theme.palette.text.secondary, theme.palette.info.main, theme.palette.secondary.main],
    legend: { bottom: 0 }, grid: { left: 8, right: 16, top: 30, bottom: 48, containLabel: true },
    tooltip: { trigger: 'axis', valueFormatter: (v: number) => formatQuantity(Math.round(v)) },
    xAxis: { type: 'category', name: t('shell.unit.week'), nameLocation: 'middle', nameGap: 26, data: rows.map((r) => shortWeek(String(r.Order_Date))) },
    yAxis: { type: 'value', name: timeline.unit || undefined },
    series: [
      ...LINES.map(([column, key]) => ({ type: 'line', name: t(key), symbolSize: 5, data: rows.map((r) => r[column]),
        lineStyle: column === 'Safety_Stock' ? { type: 'dashed' } : undefined })),
      { type: 'bar', name: t('ent.materials.open_po'), itemStyle: { opacity: 0.45 }, data: rows.map((r) => (Number(r.Open_PO_Receipts) > 0 ? r.Open_PO_Receipts : null)) },
      { type: 'bar', name: t('ent.materials.planned_po'), itemStyle: { opacity: 0.45 }, data: rows.map((r) => (Number(r.Planned_PO_Receipts) > 0 ? r.Planned_PO_Receipts : null)) },
    ],
  }), [rows, timeline.unit, t, theme])
  const value = `${timeline.plant}|${timeline.material}`
  return (
    <Card title={t('ent.materials.timeline')} sx={{ mb: 2 }}>
      <FormControl size="small" sx={{ width: '100%', maxWidth: 340, minWidth: 0, mb: 1 }}>
        <InputLabel id="material-key">{t('ent.materials.select')}</InputLabel>
        <Select labelId="material-key" label={t('ent.materials.select')} value={value}
          onChange={(e) => { const [p, m] = String(e.target.value).split('|'); onKey(p, m) }}>
          {data.keys!.map((k) => <MenuItem key={`${k.plant}|${k.material}`} value={`${k.plant}|${k.material}`}>
            {`${k.plant} · ${k.name}${k.short ? '  ⚠' : ''}`}</MenuItem>)}
        </Select>
      </FormControl>
      <EChart option={option} height={300} ariaLabel={t('ent.materials.timeline')} />
      <Typography variant="body2" color="text.secondary">{t('ent.materials.timeline_caption')}</Typography>
    </Card>
  )
}

function Expedite({ rows, scenario }: { rows: ExpediteRow[]; scenario: string }) {
  const { t } = useLabels()
  const add = useAddPullIn(scenario)
  const panel = useCountermeasurePanel(null)
  const [done, setDone] = useState(false)
  const pullIns = rows.filter((r) => r.Action === 'PULL_IN' && r.PO_ID && r.PO_ID !== '—')
  const [choice, setChoice] = useState('')
  const selected = pullIns.find((r) => `${r.PO_ID}|${r.Shortage_Week}` === choice) ?? pullIns[0]
  const note = (r: ExpediteRow) => {
    if (r.Action === 'EMERGENCY') return t('buy.emergency_note')
    const rest = Math.round((r.PO_Qty ?? 0) - r.Suggested_Qty)
    return rest > 0 ? t('buy.remaining', { n: formatQuantity(rest), week: r.PO_Arrival_Week ?? '—' }) : ''
  }
  // buyer_views.expedite_table: one column per fact; a partial pull-in notes the rest of the PO keeps its date.
  const table: Row[] = rows.map((r) => ({
    [t('buy.col.Plant_ID')]: r.Plant_ID, [t('buy.col.Material')]: r.Material, [t('buy.col.Supplier')]: r.Supplier,
    [t('buy.col.Shortage_Week')]: r.Shortage_Week, [t('buy.col.Shortfall_Qty')]: r.Shortfall_Qty,
    [t('buy.col.Action')]: t(`buy.action_short.${r.Action}`), [t('buy.col.PO_ID')]: r.PO_ID || '—',
    [t('buy.col.Open_PO_Size')]: r.PO_Qty ?? '—', [t('buy.col.PO_Arrival_Week')]: r.PO_Arrival_Week ?? '—',
    [t('buy.col.New_Arrival_Week')]: r.Shortage_Week, [t('buy.col.Weeks_Earlier')]: r.Weeks_Earlier ?? '—',
    [t('buy.col.Suggested_Qty')]: r.Suggested_Qty, [t('buy.col.Note')]: note(r),
  }))
  return (
    <Card title={t('buy.expedite_title')} caption={t('buy.expedite_caption')} sx={{ mb: 2 }}>
      {add.isError && <Alert severity="error" sx={{ mb: 1 }}>{t('web.workspace.action_failed')}</Alert>}
      {rows.length === 0 ? <Alert severity="success">{t('buy.expedite_none')}</Alert> : (
        <>
          <DataTable rows={table} label={t('buy.expedite_title')} header={(c) => c}
            widths={{ [t('buy.col.Note')]: 260, [t('buy.col.Material')]: 190, [t('buy.col.Supplier')]: 170 }} />
          <Typography variant="body2" color="text.secondary" sx={{ my: 1 }}>{t('buy.expedite_note')}</Typography>
          {selected && (
            <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} sx={{ alignItems: { sm: 'center' } }}>
              <FormControl size="small" sx={{ minWidth: 360 }}>
                <InputLabel id="cm-pick">{t('buy.add_cm_pick')}</InputLabel>
                <Select labelId="cm-pick" label={t('buy.add_cm_pick')} value={`${selected.PO_ID}|${selected.Shortage_Week}`}
                  onChange={(e) => setChoice(String(e.target.value))}>
                  {pullIns.map((r) => <MenuItem key={`${r.PO_ID}|${r.Shortage_Week}`} value={`${r.PO_ID}|${r.Shortage_Week}`}>
                    {t('buy.add_cm_option', { po: r.PO_ID, week: r.Shortage_Week, material: r.Material, plant: r.Plant_ID })}</MenuItem>)}
                </Select>
              </FormControl>
              <Button variant="outlined" startIcon={<AddTaskIcon />} disabled={add.isPending}
                onClick={() => add.mutate({ po_id: selected.PO_ID, week: selected.Shortage_Week }, { onSuccess: () => setDone(true) })}>
                {t('buy.add_cm')}</Button>
              {panel.data && panel.data.set.count > 0 && <Typography variant="body2" color="text.secondary">{t('web.materials.cm_count', { n: panel.data.set.count })}</Typography>}
            </Stack>
          )}
          <Snackbar open={done} autoHideDuration={5000} onClose={() => setDone(false)} message={t('buy.add_cm_done')} />
        </>
      )}
    </Card>
  )
}

/** Materials page (Streamlit _materials_page: enterprise_views.render_materials_page + buyer_views sections). */
export default function MaterialsPage({ plan }: { plan: PlanSummary }) {
  const { t } = useLabels()
  const scenarios = plan.scenarios ?? []
  const [scenario, setScenario] = useScenario(scenarios)
  const [area, setArea] = useUrlTab('tab', ['impact', 'supply'])
  const prefs = useViewPreferences('materials', SECTIONS)
  const [params, setParams] = useSearchParams()
  const location = useLocation()
  const from = `${location.pathname}${location.search}`
  const supplier = params.get('supplier')
  const plant = params.get('plant'), material = params.get('material')
  const span = Number(params.get('range') ?? 1)
  const view = useMaterials(scenario, supplier, plant && material ? { plant, material } : null, [1, 4, 8, 0].includes(span) ? span : 1)
  const data = view.data
  const update = (changes: Record<string, string | null>) => setParams((p) => {
    for (const [k, v] of Object.entries(changes)) { if (v) p.set(k, v); else p.delete(k) }
    return p
  }, { replace: true })
  const coverage: Row[] = (data?.coverage ?? []).map((r) => ({
    [t('buy.col.Plant_ID')]: r.Plant_ID, [t('buy.col.Material')]: r.Material, [t('buy.col.Supplier')]: r.Supplier,
    [t('buy.col.On_Hand')]: r.On_Hand, [t('buy.col.Open_PO_Qty')]: r.Open_PO_Qty,
    [t('buy.col.Coverage_Weeks')]: r.Coverage_Weeks >= r.Horizon_Weeks ? t('buy.coverage_all', { n: r.Horizon_Weeks }) : String(r.Coverage_Weeks),
    [t('buy.col.First_Uncovered_Week')]: r.First_Uncovered_Week ?? '—',
  }))

  return (
    <Box component="section" aria-labelledby="page-materials">
      <PageHeader id="page-materials" title={t('web.ia.material_risk')} subtitle={t('shell.materials.subtitle')}
        aside={<CustomizeView sections={SECTIONS} values={prefs.values} onChange={prefs.change} onReset={prefs.reset} />} />
      {view.isError && <Alert severity="error">{t('web.plan.failed')}</Alert>}
      {!data && !view.isError ? <Skeleton variant="rounded" height={420} /> : data && !data.available ? <Alert severity="info">{t('ent.materials.none')}</Alert> : data ? (
        <>
          <Stack direction={{ xs: 'column', md: 'row' }} spacing={3} sx={{ mb: 2, alignItems: { md: 'flex-end' } }}>
            <ScenarioSwitch scenarios={scenarios} value={scenario} onChange={(s) => { setScenario(s); update({ scenario: s, plant: null, material: null }) }} />
            <FormControl size="small" sx={{ minWidth: 260 }}>
              <InputLabel id="supplier-filter">{t('buy.supplier_filter')}</InputLabel>
              <Select labelId="supplier-filter" label={t('buy.supplier_filter')} value={supplier ?? ALL}
                onChange={(e) => update({ supplier: e.target.value === ALL ? null : String(e.target.value), plant: null, material: null })}>
                <MenuItem value={ALL}>{t('buy.all_suppliers')}</MenuItem>
                {data.suppliers!.map((s) => <MenuItem key={s} value={s}>{s}</MenuItem>)}
              </Select>
            </FormControl>
            {plant && <Button component={RouterLink} to={withReturn(`/capacity?scenario=${encodeURIComponent(scenario)}&plant=${encodeURIComponent(plant)}`, from)}
              size="small">{t('web.materials.view_plant_risks')}</Button>}
            {plant && material && <Button component={RouterLink} to={withReturn(`/risks?scenario=${encodeURIComponent(scenario)}`, from)}
              size="small">{t('web.ia.view_product_risk')}</Button>}
          </Stack>
          <Tabs value={area} data-view-focus onChange={(_, next: 'impact' | 'supply') => setArea(next)} sx={{ mb: 2, borderBottom: 1, borderColor: 'divider', '& .MuiTab-root': { minHeight: 44 } }}>
            <Tab value="impact" label={t('web.materials.impact')} />
            <Tab value="supply" label={t('web.materials.supply')} />
          </Tabs>
          {area === 'impact' && <>
            <Typography component="h2" variant="h2" sx={{ mb: 0.5 }}>{t('ent.materials.shortages')}<MetricHelp helpKey="web.ia.help.material_shortage" /></Typography>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>{t('ent.materials.shortages_caption')}</Typography>
            {data.shortages!.length === 0 ? <Alert severity="success">{t('ent.materials.no_shortage')}</Alert> :
              <Box sx={{ maxWidth: 820, mb: 2 }}>
                {[...data.shortages!].sort((a, b) => Number(b.Unmet_Production_Qty ?? 0) - Number(a.Unmet_Production_Qty ?? 0)).slice(0, 3).map((row) => {
                  const key = `${row.Plant_ID}|${row.Material_ID}`
                  const supplierName = String(row.Supplier ?? '').trim() || t('web.materials.supplier_unknown')
                  return <Accordion key={key} expanded={plant === String(row.Plant_ID) && material === String(row.Material_ID)} disableGutters
                    onChange={(_, open) => update({ plant: open ? String(row.Plant_ID) : null, material: open ? String(row.Material_ID) : null })}
                    sx={{ bgcolor: 'transparent', boxShadow: 'none', borderBottom: 1, borderColor: 'divider', '&:before': { display: 'none' } }}>
                    <AccordionSummary id={`shortage-${key}`} aria-controls={`shortage-details-${key}`} expandIcon={<ExpandMoreIcon />}
                      sx={{ px: 0.5, '& .MuiAccordionSummary-content': { my: 1.25, minWidth: 0 } }}>
                      <Stack direction={{ xs: 'column', sm: 'row' }} sx={{ width: '100%', gap: { xs: 0.5, sm: 2 }, alignItems: { sm: 'center' } }}>
                        <Box sx={{ minWidth: 0, flex: 1 }}>
                          <Typography sx={{ fontWeight: 600 }}>{String(row.Material_Name ?? row.Material_ID)}</Typography>
                          <Typography variant="caption" color="text.secondary">{String(row.Plant_ID)} · {String(row.Affected_Products ?? '')}</Typography>
                          <Typography variant="body2" color="text.secondary" sx={{ mt: 0.25 }}>
                            {t('buy.col.Supplier')}：{supplierName}
                          </Typography>
                        </Box>
                        <Typography variant="body2" color="error.main" sx={{ flexShrink: 0 }}>
                          {formatQuantity(Number(row.Unmet_Production_Qty ?? 0))} {t('shell.unit.units')}
                        </Typography>
                      </Stack>
                    </AccordionSummary>
                    <AccordionDetails sx={{ px: 1, pt: 0, pb: 1.5 }}>
                      <Stack direction={{ xs: 'column', sm: 'row' }} sx={{ gap: { xs: 0.75, sm: 3 }, flexWrap: 'wrap' }}>
                        <Box><Typography variant="caption" color="text.secondary">{t('buy.col.Supplier')}</Typography>
                          <Typography variant="body2">{supplierName}</Typography></Box>
                        {row.Lead_Time_Weeks != null && <Box><Typography variant="caption" color="text.secondary">{t('buy.col.Lead_Time_Weeks')}</Typography>
                          <Typography variant="body2">{formatQuantity(Number(row.Lead_Time_Weeks))}</Typography></Box>}
                        <Box><Typography variant="caption" color="text.secondary">{t('field.Shortage_Weeks')}</Typography>
                          <Typography variant="body2">{String(row.Shortage_Weeks ?? '—')}</Typography></Box>
                        <Box><Typography variant="caption" color="text.secondary">{t('field.Affected_Products')}</Typography>
                          <Typography variant="body2">{String(row.Affected_Products ?? '—')}</Typography></Box>
                      </Stack>
                    </AccordionDetails>
                  </Accordion>
                })}
              </Box>}
            {prefs.visible('timeline') && plant && material && data.timeline && <Timeline data={data} onKey={(p, m) => update({ plant: p, material: m })} />}
            {prefs.visible('shortageTable') && <Accordion disableGutters variant="outlined" sx={{ mb: 2 }}>
              <AccordionSummary expandIcon={<ExpandMoreIcon />}>{t('web.materials.full_shortages')}</AccordionSummary>
              <AccordionDetails><DataTable rows={data.shortages!} label={t('ent.materials.shortages')} /></AccordionDetails>
            </Accordion>}
            {prefs.visible('metrics') && data.kpis && <Accordion disableGutters variant="outlined" sx={{ mb: 2 }}>
              <AccordionSummary expandIcon={<ExpandMoreIcon />}>{t('web.materials.all_metrics')}</AccordionSummary>
              <AccordionDetails><EnterpriseKpis kpis={data.kpis} /></AccordionDetails>
            </Accordion>}
          </>}
          {area === 'supply' && <>
          <Card title={t('buy.summary_title')} sx={{ mb: 2 }}>
            <RangeSwitch range={data.range!} onChange={(n) => update({ range: String(n) })} />
            <Typography variant="body2" color="text.secondary" sx={{ my: 1 }}>
              {data.range!.start === data.range!.end ? t('buy.summary_caption_week', { start: data.range!.start })
                : t('buy.summary_caption', { start: data.range!.start, end: data.range!.end })}</Typography>
            <SupplierOverview rows={data.supplier_overview!} />
          </Card>
          <Expedite rows={data.expedite!} scenario={scenario} />
          {prefs.visible('supplyDetails') && <Accordion disableGutters variant="outlined" sx={{ mb: 2 }}>
            <AccordionSummary expandIcon={<ExpandMoreIcon />}><Typography component="h2" variant="h4">{t('web.materials.details')}</Typography></AccordionSummary>
            <AccordionDetails>
              <Card title={t('buy.schedule_title')} caption={t('buy.schedule_caption')} sx={{ mb: 2 }}>
                <OrderSchedule rows={data.order_schedule!} weeks={data.range!.weeks} />
              </Card>
              <Card title={t('buy.coverage_title')} caption={t('buy.coverage_caption')} sx={{ mb: 2 }}>
                {coverage.length > 0 && <DataTable rows={coverage} label={t('buy.coverage_title')} header={(c) => c}
                  widths={{ [t('buy.col.Material')]: 190, [t('buy.col.Supplier')]: 170 }} />}
              </Card>
              <Card title={t('ent.materials.planned_title')} caption={t('ent.materials.planned_caption')} sx={{ mb: 2 }}>
                {data.planned!.length > 0 && <DataTable rows={data.planned!} label={t('ent.materials.planned_title')} height={420} />}
                {data.past_due!.length > 0 && (
                  <Box sx={{ mt: 2 }}>
                    <Typography sx={{ fontWeight: 600 }}>{t('ent.materials.past_due_title', { n: data.past_due!.length })}</Typography>
                    <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>{t('ent.materials.past_due_caption')}</Typography>
                    <DataTable rows={data.past_due!} label={t('ent.materials.past_due_title', { n: data.past_due!.length })} />
                  </Box>
                )}
              </Card>
            </AccordionDetails>
          </Accordion>}
          <Accordion disableGutters variant="outlined" sx={{ mb: 2 }}>
            <AccordionSummary expandIcon={<ExpandMoreIcon />}>{t('web.materials.guide')}</AccordionSummary>
            <AccordionDetails><Alert severity="info" data-testid="materials-guide">
              <Box component="ul" sx={{ m: 0, pl: 2 }}>
                {['ent.materials.guide_planned', 'ent.materials.guide_expedite', 'ent.materials.guide_past_due'].map((key) =>
                  <li key={key}><Md text={t(key)} /></li>)}
              </Box>
            </Alert></AccordionDetails>
          </Accordion>
          </>}
        </>
      ) : null}
    </Box>
  )
}
