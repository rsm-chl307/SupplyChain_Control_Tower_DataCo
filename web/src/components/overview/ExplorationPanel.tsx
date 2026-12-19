import ArrowForwardIcon from '@mui/icons-material/ArrowForward'
import { Box, Button, Chip, Stack, Tab, Tabs, Typography } from '@mui/material'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import type { Overview } from '../../api/plan'
import { formatPoints, formatRatio, formatSignedQuantity } from '../../lib/format'
import { useLabels } from '../../lib/labels'
import CapacityHeatmap from './CapacityHeatmap'
import MainCauses from './MainCauses'
import ScenarioStrip from './ScenarioStrip'

/** One question at a time, with actual plan values and an optional inline full view. */
export default function ExplorationPanel({ data, onSelect }: { data: Overview; onSelect: (scenario: string) => void }) {
  const { t, scenario } = useLabels()
  const [section, setSection] = useState<'cause' | 'capacity' | 'scenario'>('cause')
  const [expanded, setExpanded] = useState(false)
  const query = `scenario=${encodeURIComponent(data.scenario)}`
  const parts = [...data.causes.split].sort((a, b) => b.qty - a.qty)
  const plants = [...data.plants].sort((a, b) => b.weeks - a.weeks).slice(0, 3)
  return <Box sx={{ mb: 4 }}>
    <Typography component="h2" variant="h2" sx={{ mb: 0.5 }}>{t('web.overview.explore')}</Typography>
    <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>{t('web.overview.explore_caption')}</Typography>
    <Tabs value={section} onChange={(_, value: typeof section) => { setSection(value); setExpanded(false) }} variant="scrollable" scrollButtons="auto"
      sx={{ mb: 2, borderBottom: 1, borderColor: 'divider', '& .MuiTab-root': { minHeight: 44 } }}>
      <Tab value="cause" label={t('web.overview.explore.cause')} />
      <Tab value="capacity" label={t('web.overview.explore.capacity')} />
      <Tab value="scenario" label={t('web.overview.explore.scenario')} />
    </Tabs>
    {section === 'cause' && <>
      <Typography variant="body2" sx={{ mb: 1.5 }}>{t('web.overview.question.cause')}</Typography>
      {parts.length === 0 ? <Typography color="text.secondary">{t('cause.conclusion.none')}</Typography> : <Stack spacing={1.1} sx={{ maxWidth: 720 }}>
        {parts.slice(0, 4).map((part, index) => <Stack key={part.cause} direction="row" spacing={1.5} sx={{ alignItems: 'center' }}>
          <Typography variant="body2" sx={{ width: 128, flexShrink: 0 }}>{t(`cause.${part.cause}`)}</Typography>
          <Box sx={{ height: 8, flex: 1, bgcolor: 'action.hover', borderRadius: 1, overflow: 'hidden' }}>
            <Box sx={{ height: '100%', width: `${Math.max(0, Math.min(100, part.share * 100))}%`, bgcolor: index === 0 ? 'error.main' : 'text.secondary' }} />
          </Box>
          <Typography variant="body2" sx={{ width: 54, textAlign: 'right', fontVariantNumeric: 'tabular-nums' }}>{formatRatio(part.share)}</Typography>
        </Stack>)}
      </Stack>}
      <Stack direction="row" spacing={1} sx={{ mt: 1.5, flexWrap: 'wrap' }}>
        <Button size="small" onClick={() => setExpanded((value) => !value)}>{t(expanded ? 'web.overview.hide_analysis' : 'web.overview.show_analysis')}</Button>
        <Button size="small" component={Link} to={`/investigation?${query}`} endIcon={<ArrowForwardIcon />}>{t('web.overview.investigate_cause')}</Button>
      </Stack>
      {expanded && <Box sx={{ mt: 2 }}><MainCauses causes={data.causes} scenario={data.scenario} /></Box>}
    </>}
    {section === 'capacity' && <>
      <Typography variant="body2" sx={{ mb: 1.5 }}>{t('web.overview.question.capacity')}</Typography>
      <Stack sx={{ maxWidth: 720 }}>
        {plants.map((plant) => <Box key={plant.plant} component={Link} to={`/capacity?${query}&plant=${encodeURIComponent(plant.plant)}`}
          sx={{ display: 'flex', alignItems: 'center', gap: 2, py: 1.15, borderBottom: 1, borderColor: 'divider', color: 'text.primary', textDecoration: 'none', '&:hover': { color: 'primary.main' } }}>
          <Typography sx={{ minWidth: 72, fontWeight: 600 }}>{plant.plant}</Typography>
          <Box sx={{ height: 7, flex: 1, bgcolor: 'action.hover', borderRadius: 1, overflow: 'hidden' }}>
            <Box sx={{ height: '100%', width: `${Math.max(0, Math.min(100, (plant.utilization ?? 0) * 100))}%`, bgcolor: plant.weeks ? 'warning.main' : 'success.main' }} />
          </Box>
          <Typography variant="body2" sx={{ minWidth: 58, textAlign: 'right', fontVariantNumeric: 'tabular-nums' }}>{formatRatio(plant.utilization)}</Typography>
          <Typography variant="caption" color="text.secondary" sx={{ minWidth: 90, textAlign: 'right' }}>{t('web.overview.capacity_weeks', { n: plant.weeks })}</Typography>
        </Box>)}
      </Stack>
      <Stack direction="row" spacing={1} sx={{ mt: 1.5, flexWrap: 'wrap' }}>
        <Button size="small" onClick={() => setExpanded((value) => !value)}>{t(expanded ? 'web.overview.hide_heatmap' : 'web.overview.show_heatmap')}</Button>
        <Button size="small" component={Link} to={`/capacity?${query}`} endIcon={<ArrowForwardIcon />}>{t('web.overview.investigate_capacity')}</Button>
      </Stack>
      {expanded && <Box sx={{ mt: 2 }}><CapacityHeatmap data={data} /></Box>}
    </>}
    {section === 'scenario' && <>
      <Typography variant="body2" sx={{ mb: 1.5 }}>{t('web.overview.question.scenario')}</Typography>
      <Stack sx={{ maxWidth: 720 }}>
        {data.strip.filter((item) => item.scenario !== 'Baseline').map((item) => <Box key={item.scenario}
          sx={{ display: 'flex', gap: 1.5, py: 1.2, borderBottom: 1, borderColor: 'divider', alignItems: 'center', flexWrap: 'wrap' }}>
          <Button size="small" onClick={() => onSelect(item.scenario)} sx={{ minWidth: 150, justifyContent: 'flex-start', px: 0 }}>{scenario(item.scenario)}</Button>
          <Typography variant="body2" color={item.rate_change !== null && item.rate_change < 0 ? 'error.main' : 'text.secondary'}>{formatPoints(item.rate_change)}</Typography>
          <Typography variant="body2" color="text.secondary">{t('web.overview.backlog_delta', { value: formatSignedQuantity(item.backlog_change) })}</Typography>
          {item.scenario === data.scenario && <Chip size="small" label={t('shell.overview.strip_current')} />}
        </Box>)}
      </Stack>
      <Stack direction="row" spacing={1} sx={{ mt: 1.5, flexWrap: 'wrap' }}>
        <Button size="small" onClick={() => setExpanded((value) => !value)}>{t(expanded ? 'web.overview.hide_analysis' : 'web.overview.show_comparison')}</Button>
        <Button size="small" component={Link} to={`/scenarios?${query}`} endIcon={<ArrowForwardIcon />}>{t('web.overview.full_scenarios')}</Button>
      </Stack>
      {expanded && <Box sx={{ mt: 2 }}><ScenarioStrip data={data} onSelect={onSelect} /></Box>}
    </>}
  </Box>
}
