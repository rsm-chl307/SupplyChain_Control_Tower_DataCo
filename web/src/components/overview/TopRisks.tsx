import ArrowForwardIcon from '@mui/icons-material/ArrowForward'
import { Box, Button, Chip, Link as MuiLink, Stack, Typography } from '@mui/material'
import { Link, useSearchParams } from 'react-router-dom'
import type { Overview } from '../../api/plan'
import { formatQuantity, formatRatio } from '../../lib/format'
import { useLabels } from '../../lib/labels'
import Card from '../Card'

/** The first products in the engine's risk order (Streamlit _top_risks, limit 5). */
export default function TopRisks({ data }: { data: Overview }) {
  const { t, localize } = useLabels()
  const [params] = useSearchParams()
  return (
    <Card title={t('shell.overview.top_risks')} sx={{ height: '100%' }}>
      {data.top_risks.length === 0 ? <Typography color="text.secondary">{t('shell.overview.no_risks')}</Typography> : (
        <Stack spacing={1.25} component="ol" sx={{ m: 0, p: 0, listStyle: 'none' }}>
          {data.top_risks.map((r) => (
            <Box component="li" key={r.product_id}>
              <Stack sx={{ alignItems: 'center' }} direction="row" spacing={1}>
                <Chip size="small" color={r.category === 'At Risk' ? 'error' : 'warning'} label={localize(r.category)} />
                <MuiLink component={Link} to={`/risks?scenario=${encodeURIComponent(data.scenario)}&product=${encodeURIComponent(r.product_id)}`}
                  sx={{ fontWeight: 600, color: 'text.primary', textDecorationColor: 'divider', '&:hover': { color: 'primary.main' } }}>{r.name}</MuiLink>
              </Stack>
              <Typography variant="body2" color="text.secondary">
                {t('shell.overview.risk_line', { rate: formatRatio(r.rate), backlog: formatQuantity(r.backlog) })}
              </Typography>
            </Box>
          ))}
        </Stack>
      )}
      <Button size="small" sx={{ mt: 1 }} component={Link} to={`/risks?${params}`} endIcon={<ArrowForwardIcon />}>{t('shell.status.view_risks')}</Button>
    </Card>
  )
}
