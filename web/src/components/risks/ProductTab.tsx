import ArrowForwardIcon from '@mui/icons-material/ArrowForward'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import InfoOutlinedIcon from '@mui/icons-material/InfoOutlined'
import {
  Accordion, AccordionDetails, AccordionSummary, Box, Button, FormControl, Grid, InputLabel, MenuItem, Select, Skeleton,
  Stack, Tooltip, Typography,
} from '@mui/material'
import { useMemo } from 'react'
import { useProduct, type ProductView, type RisksView } from '../../api/pages'
import type { Row } from '../../api/plan'
import { formatQuantity, shortWeek } from '../../lib/format'
import { useLabels } from '../../lib/labels'
import { translateRisk } from '../../lib/riskText'
import { CHART_COLORS } from '../../theme'
import Card from '../Card'
import EChart from '../charts/EChart'
import DataTable from '../DataTable'
import { MetricCard, SectionTitle } from './shared'

const SERIES: [string, string][] = [['Scenario_Qualified_Demand', 'risk.product.series.demand'],
  ['Internal_Production_Qty', 'risk.product.series.production'], ['Ending_Inventory', 'risk.product.series.inventory'],
  ['Ending_Backlog', 'risk.product.series.backlog']]

function ProductDashboard({ data, onInvestigate }: { data: ProductView; onInvestigate: () => void }) {
  const { t, scenario, zh, localize, metric } = useLabels()
  const option = useMemo(() => ({
    color: CHART_COLORS, legend: { bottom: 0 }, grid: { left: 8, right: 16, top: 30, bottom: 40, containLabel: true },
    tooltip: { trigger: 'axis', valueFormatter: (v: number) => formatQuantity(v) },
    xAxis: { type: 'category', name: t('shell.unit.week'), nameLocation: 'middle', nameGap: 26,
      data: data.series.map((r) => shortWeek(String(r.Order_Date))) },
    yAxis: { type: 'value', name: t('risk.product.units') },
    series: SERIES.map(([column, key]) => ({ type: 'line', name: t(key), symbolSize: 5, data: data.series.map((r) => r[column]) })),
  }), [data, t])
  const reasonRender = { Risk_Reason: (v: Row[string]) => translateRisk(v, t, zh), Scenario: (v: Row[string]) => scenario(String(v)),
    Risk_Category: (v: Row[string]) => localize(v) }
  return (
    <Box sx={{ mt: 2 }}>
      <SectionTitle>{t('risk.product.title', { name: data.name, id: data.product_id })}</SectionTitle>
      <Grid container spacing={1.5} sx={{ mb: 1 }}>
        {data.cards.map((c) => <Grid key={c.metric} size={{ xs: 6, md: 12 / 5 }}><MetricCard {...c} /></Grid>)}
      </Grid>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>{translateRisk(data.reason, t, zh)}</Typography>
      {data.series.length > 0 && (
        <Card title={t('risk.product.weekly_title')} variant="outlined" sx={{ mb: 2 }}>
          <EChart option={option} height={280} ariaLabel={t('risk.product.weekly_title')} />
          <Typography variant="body2" color="text.secondary">
            {data.problem ? t('risk.product.problem_weeks', data.problem) : t('risk.product.no_problem_weeks')}
          </Typography>
          <Accordion disableGutters variant="outlined" sx={{ mt: 1.5 }}>
            <AccordionSummary expandIcon={<ExpandMoreIcon />}>{t('risk.product.weekly_table')}</AccordionSummary>
            <AccordionDetails>
              <DataTable rows={data.weekly_table} label={t('risk.product.weekly_table')}
                header={(c) => (c === 'Plant_Short' ? t('risk.product.plant_short') : metric(c))}
                render={{ Plant_Short: (v) => (v ? '✓' : '') }} />
            </AccordionDetails>
          </Accordion>
        </Card>
      )}
      {data.scenarios && (
        <Card title={t('risk.product.scenarios_title')} variant="outlined" sx={{ mb: 2 }}>
          <DataTable rows={data.scenarios} label={t('risk.product.scenarios_title')} render={reasonRender} />
        </Card>
      )}
      <Tooltip describeChild title={t('risk.investigate_product_help')}>
        <Button variant="outlined" endIcon={<ArrowForwardIcon />} onClick={onInvestigate}>{t('ui.planning_risk_summary.cd5bf6fd2ea6')}</Button>
      </Tooltip>
    </Box>
  )
}

/** Product risk tab: the ranked list, then one product's dashboard (Streamlit product_tab). */
export default function ProductTab({ view, product, onProduct, onInvestigate }: {
  view: RisksView; product: string | null; onProduct: (id: string) => void
  onInvestigate: (product: string, week: string | null) => void
}) {
  const { t, zh, localize, metric } = useLabels()
  const ids = view.products.map((r) => String(r['Product Card Id']))
  const selected = product && ids.includes(product) ? product : ids[0] ?? null
  const detail = useProduct(view.scenario, selected)
  const names = Object.fromEntries(view.products.map((r) => [String(r['Product Card Id']), String(r.Product_Name)]))
  return (
    <>
      <Stack direction="row" spacing={0.5} sx={{ alignItems: 'center', mb: 1 }}>
        <InfoOutlinedIcon fontSize="small" color="action" />
        <Typography variant="body2" color="text.secondary">{t('ui.planning_risk_summary.0d67cc257fa2')}</Typography>
      </Stack>
      <DataTable rows={view.products} columns={view.product_compact} label={t('nav.product_risk')} height={380}
        header={(c) => (c === 'Product_Name' ? metric('Product Name') : metric(c))}
        render={{ Risk_Reason: (v) => translateRisk(v, t, zh), Risk_Category: (v) => localize(v) }} />
      {selected && (
        <FormControl size="small" sx={{ mt: 2, minWidth: 320 }}>
          <InputLabel id="risk-product-label">{t('ui.planning_risk_summary.fc629b4f441b')}</InputLabel>
          <Select labelId="risk-product-label" label={t('ui.planning_risk_summary.fc629b4f441b')} value={selected}
            onChange={(e) => onProduct(String(e.target.value))}>
            {ids.map((id) => <MenuItem key={id} value={id}>{`${names[id]} (${id})`}</MenuItem>)}
          </Select>
        </FormControl>
      )}
      {detail.isLoading && <Skeleton variant="rounded" height={320} sx={{ mt: 2 }} />}
      {detail.data && <ProductDashboard data={detail.data}
        onInvestigate={() => onInvestigate(detail.data.product_id, detail.data.first_problem_week)} />}
    </>
  )
}
