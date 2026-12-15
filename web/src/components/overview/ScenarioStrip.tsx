import ArrowForwardIcon from '@mui/icons-material/ArrowForward'
import { Button, Chip, Grid, Paper, Typography } from '@mui/material'
import type { Overview } from '../../api/plan'
import { formatPoints, formatQuantity, formatRatio, formatSignedQuantity } from '../../lib/format'
import { useLabels } from '../../lib/labels'
import Card from '../Card'

/** Every scenario side by side (Streamlit _scenario_risk_strip). */
export default function ScenarioStrip({ data, onSelect }: { data: Overview; onSelect: (s: string) => void }) {
  const { t, scenario } = useLabels()
  return (
    <Card title={t('shell.overview.strip_title')} caption={t('shell.overview.strip_caption')} sx={{ mb: 2 }}>
      <Grid container spacing={1.5}>
        {data.strip.map((item) => {
          const color = item.rate_change !== null && item.rate_change < 0 ? 'error.main'
            : item.rate_change !== null && item.rate_change > 0 ? 'success.main' : 'text.secondary'
          const current = item.scenario === data.scenario
          return (
            <Grid key={item.scenario} size={{ xs: 12, sm: 6, md: 12 / data.strip.length }}>
              <Paper sx={{ p: 1.5, height: '100%', borderColor: current ? 'primary.main' : undefined, borderWidth: current ? 2 : 1 }}
                data-testid={`strip-${item.scenario}`}>
                <Typography sx={{ fontWeight: 600, mb: 0.5 }}>{scenario(item.scenario)}</Typography>
                {item.at_risk
                  ? <Chip size="small" color="error" label={t('shell.status.at_risk', { n: item.at_risk })} />
                  : <Chip size="small" color="success" label={t('shell.status.healthy')} />}
                <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
                  {t('shell.overview.strip_line', { rate: formatRatio(item.rate), backlog: formatQuantity(item.backlog), weeks: item.bottleneck_weeks })}
                </Typography>
                {item.scenario === 'Baseline'
                  ? <Typography variant="body2" color="text.secondary">{t('shell.overview.strip_reference')}</Typography>
                  : <Typography variant="body2" sx={{ color }}>
                      {t('shell.overview.strip_delta', { rate: formatPoints(item.rate_change), backlog: formatSignedQuantity(item.backlog_change) })}
                    </Typography>}
                {current
                  ? <Typography variant="body2" color="primary" sx={{ mt: 0.5 }}>{t('shell.overview.strip_current')}</Typography>
                  : <Button size="small" sx={{ mt: 0.5, px: 0 }} endIcon={<ArrowForwardIcon />} onClick={() => onSelect(item.scenario)}>{t('shell.overview.strip_view')}</Button>}
              </Paper>
            </Grid>
          )
        })}
      </Grid>
    </Card>
  )
}
