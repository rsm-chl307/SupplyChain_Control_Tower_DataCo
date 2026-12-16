import { Chip, Paper, Tooltip, Typography } from '@mui/material'
import { Fragment, type ReactNode } from 'react'
import { formatPoints, formatQuantity, formatRatio, formatSignedQuantity } from '../../lib/format'
import { isRatio, useLabels } from '../../lib/labels'

/** Renders the Streamlit locale strings' **bold** markers (the only markdown they use here). */
export function Md({ text }: { text: string }) {
  const parts = text.split('**')
  return <>{parts.map((part, i) => (i % 2 ? <strong key={i}>{part}</strong> : <Fragment key={i}>{part}</Fragment>))}</>
}

export function SectionTitle({ children }: { children: ReactNode }) {
  return <Typography variant="h4" component="h3" sx={{ mt: 2, mb: 1 }}>{children}</Typography>
}

/** One metric card with an optional change vs Baseline (st.metric with delta_color). */
export function MetricCard({ metric, value, change, better, label, help }: {
  metric: string; value: number | null; change?: number | null; better?: 'higher' | 'lower' | 'neutral'; label?: string; help?: string
}) {
  const { t, metric: name, metricHelp } = useLabels()
  const ratio = isRatio(metric)
  const delta = change === null || change === undefined ? null : ratio ? formatPoints(change) : formatSignedQuantity(change)
  const good = change !== null && change !== undefined && change !== 0 && better !== 'neutral'
    ? (better === 'higher' ? change > 0 : change < 0) : null
  return (
    <Paper variant="outlined" sx={{ p: 1.5, height: '100%' }}>
      <Tooltip title={help ?? metricHelp(metric) ?? ''} placement="top-start">
        <Typography variant="body2" color="text.secondary" noWrap>{label ?? name(metric)}</Typography>
      </Tooltip>
      <Typography sx={{ fontSize: '1.5rem', fontWeight: 600, lineHeight: 1.3 }}>
        {value === null ? 'N/A' : ratio ? formatRatio(value) : formatQuantity(value)}
      </Typography>
      {delta && <Chip size="small" variant="outlined" color={good === null ? 'default' : good ? 'success' : 'error'}
        label={`${delta} ${t('shell.kpi.vs_baseline')}`} />}
    </Paper>
  )
}
