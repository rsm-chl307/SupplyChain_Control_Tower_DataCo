import { Alert, Box, Grid, Link as MuiLink, Typography } from '@mui/material'
import { useTheme } from '@mui/material/styles'
import { useMemo } from 'react'
import { Link } from 'react-router-dom'
import type { CauseItem, Causes } from '../../api/plan'
import { formatQuantity, formatRatio } from '../../lib/format'
import { useLabels } from '../../lib/labels'
import Card from '../Card'
import EChart from '../charts/EChart'

const TOLERANCE = 1e-6

function TopList({ title, items, href }: { title: string; items: CauseItem[]; href?: (item: CauseItem) => string }) {
  const { t } = useLabels()
  return (
    <Box sx={{ mb: 1.5 }}>
      <Typography sx={{ fontWeight: 600 }}>{title}</Typography>
      {items.length === 0 ? <Typography variant="body2" color="text.secondary">{t('cause.top_none')}</Typography> : (
        <Box component="ul" sx={{ m: 0, pl: 2.5 }}>
          {items.map((item) => {
            const label = `${item.name} · ${item.plant} · ${formatQuantity(Math.round(item.qty))}`
            return <li key={item.plant + item.item}>{href ? <MuiLink component={Link} to={href(item)}>{label}</MuiLink> : label}</li>
          })}
        </Box>
      )}
    </Box>
  )
}

/** "Main shortage causes" card (Streamlit action_views.render_main_causes). */
export default function MainCauses({ causes, scenario }: { causes: Causes; scenario: string }) {
  const { t } = useLabels()
  const theme = useTheme()
  const option = useMemo(() => ({
    grid: { left: 8, right: 56, top: 8, bottom: 24, containLabel: true },
    xAxis: { type: 'value', name: t('cause.axis'), nameLocation: 'middle', nameGap: 26 },
    yAxis: { type: 'category', inverse: true, data: causes.split.map((s) => t(`cause.${s.cause}`)) },
    tooltip: { trigger: 'item', valueFormatter: (v: number) => formatQuantity(Math.round(v)) },
    series: [{ type: 'bar', data: causes.split.map((s) => s.qty), itemStyle: { color: theme.palette.error.main },
      label: { show: true, position: 'right', formatter: (p: { dataIndex: number }) => formatRatio(causes.split[p.dataIndex].share) } }],
  }), [causes, t, theme])

  let conclusion = t('cause.conclusion.none')
  if (causes.lead) {
    const cause = t(`cause.${causes.lead.cause}`)
    conclusion = causes.lead.item
      ? t('cause.conclusion.main', { share: formatRatio(causes.lead.share), cause, item: causes.lead.item })
      : t('cause.conclusion.plain', { share: formatRatio(causes.lead.share), cause })
  }
  return (
    <Card title={t('cause.title')} caption={t('cause.caption')} sx={{ mb: 2 }}>
      {causes.total <= TOLERANCE ? <Alert severity="success">{conclusion}</Alert> : (
        <>
          <Typography variant="h4" component="p" sx={{ mb: 1 }} data-testid="cause-conclusion">{conclusion}</Typography>
          <Grid container spacing={2}>
            <Grid size={{ xs: 12, md: 7 }}>
              <EChart option={option} height={40 * causes.split.length + 50} ariaLabel={t('cause.title')} />
            </Grid>
            <Grid size={{ xs: 12, md: 5 }}>
              {causes.line_model ? (
                <>
                  <TopList title={t('cause.top_materials')} items={causes.materials}
                    href={(i) => `/materials?scenario=${encodeURIComponent(scenario)}&plant=${encodeURIComponent(i.plant)}&material=${encodeURIComponent(i.item)}`} />
                  <TopList title={t('cause.top_lines')} items={causes.lines}
                    href={(i) => `/capacity?scenario=${encodeURIComponent(scenario)}&plant=${encodeURIComponent(i.plant)}&line=${encodeURIComponent(i.item)}`} />
                </>
              ) : <TopList title={t('cause.top_plants')} items={causes.plants} />}
            </Grid>
          </Grid>
          {!causes.line_model && <Typography variant="body2" color="text.secondary">{t('cause.pool_note')}</Typography>}
        </>
      )}
    </Card>
  )
}
