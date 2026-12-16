import ArrowForwardIcon from '@mui/icons-material/ArrowForward'
import { Alert, Button, Chip, Stack } from '@mui/material'
import { Link, useSearchParams } from 'react-router-dom'
import type { Overview } from '../../api/plan'
import { formatQuantity } from '../../lib/format'
import { useLabels } from '../../lib/labels'

/** One-sentence headline and status badges (Streamlit _risk_alert and _risk_status, counts=False). */
export default function RiskAlert({ data, link = true }: { data: Overview; link?: boolean }) {
  const { t, scenario, zh } = useLabels()
  const [params] = useSearchParams()
  const alert = data.alert
  if (!alert) return null
  const name = scenario(data.scenario)
  const plant = alert.plant ? (zh ? '' : ' ') + t('shell.alert.plant', alert.plant) : ''
  const text = alert.level === 'at_risk'
    ? t('shell.alert.at_risk', { scenario: name, n: alert.n, units: formatQuantity(alert.units) })
    : alert.level === 'watch' ? t('shell.alert.watch', { scenario: name, n: alert.n }) : t('shell.alert.healthy', { scenario: name })
  const severity = alert.level === 'at_risk' ? 'error' : alert.level === 'watch' ? 'warning' : 'success'
  return (
    <>
      <Alert severity={severity} sx={{ mb: 1 }} data-testid="risk-alert">{text + plant}</Alert>
      <Stack direction="row" spacing={1} sx={{ alignItems: 'center', mb: 2, flexWrap: 'wrap', rowGap: 1 }}>
        {alert.level === 'at_risk' && data.watch > 0 && <Chip size="small" color="warning" label={t('shell.status.watch', { n: data.watch })} />}
        {data.bottleneck_weeks > 0 && <Chip size="small" label={t('shell.status.bottlenecks', { n: data.bottleneck_weeks })} />}
        {data.custom_thresholds && <Chip size="small" color="info" label={t('risk.cfg.custom_badge')} />}
        {link && <Button size="small" component={Link} to={`/risks?${params}`} endIcon={<ArrowForwardIcon />}>{t('shell.status.view_risks')}</Button>}
      </Stack>
    </>
  )
}
