import ArrowForwardRoundedIcon from '@mui/icons-material/ArrowForwardRounded'
import ReplayRoundedIcon from '@mui/icons-material/ReplayRounded'
import { Box, Button, Chip, Grid, Paper, Stack, Typography, useMediaQuery } from '@mui/material'
import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { demoSnapshot } from './demoSnapshot'

const STEPS = ['risk', 'constraint', 'scenario'] as const
type Step = (typeof STEPS)[number]

const pct = (value: number) => `${(value * 100).toFixed(1)}%`

function StoryVisual({ step, active, mobile }: { step: Step; active: boolean; mobile?: boolean }) {
  const { t } = useTranslation()
  const baseline = demoSnapshot.baseline
  const changed = demoSnapshot.changed

  return (
    <Paper aria-hidden={!mobile && !active} className={`${mobile ? 'story-panel-mobile' : 'story-panel'} ${active ? 'is-active' : ''}`}
      sx={{ p: { xs: 2.5, sm: 3.5 }, minHeight: { xs: 340, md: 440 }, height: '100%',
        borderColor: 'divider', boxShadow: '0 20px 60px rgba(24, 42, 58, .08)',
        display: 'flex', flexDirection: 'column', gap: 3, overflow: 'hidden' }}>
      <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center' }}>
        <Chip size="small" variant="outlined" label={t('web.portal.story.synthetic')} />
        <Typography variant="caption" color="text.secondary">{String(STEPS.indexOf(step) + 1).padStart(2, '0')} / 03</Typography>
      </Stack>

      {step === 'risk' && <Box sx={{ flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
        <Stack direction="row" sx={{ alignItems: 'flex-end', justifyContent: 'space-between', gap: 2 }}>
          <Box>
            <Typography variant="body2" color="text.secondary">{t('web.portal.story.at_risk')}</Typography>
            <Typography sx={{ fontSize: { xs: '3.3rem', md: '4.6rem' }, fontWeight: 750, lineHeight: 1.1, color: 'error.main' }}>
              {baseline.atRisk}
            </Typography>
          </Box>
          <Chip color="warning" variant="outlined"
            label={t('web.portal.story.bottleneck_weeks', { plant: demoSnapshot.constraint.plant,
              weeks: baseline.bottleneckWeeks, total: baseline.horizonWeeks })} />
        </Stack>
        <Box>
          <Typography variant="body2" sx={{ mb: 1.5, fontWeight: 600 }}>
            {t('web.portal.story.capacity_weeks', { plant: demoSnapshot.constraint.plant })}
          </Typography>
          <Box role="img" aria-label={t('web.portal.story.heatmap_a11y', { plant: demoSnapshot.constraint.plant,
            weeks: baseline.bottleneckWeeks, total: baseline.horizonWeeks })}
            sx={{ display: 'grid', gridTemplateColumns: 'repeat(8, 1fr)', gap: 1 }}>
            {Array.from({ length: baseline.horizonWeeks }, (_, i) => <Box key={i} aria-hidden sx={{
              height: { xs: 25, md: 31 }, borderRadius: 1, bgcolor: 'error.main', opacity: .72,
            }} />)}
          </Box>
        </Box>
      </Box>}

      {step === 'constraint' && <Stack spacing={2.5} sx={{ flex: 1, justifyContent: 'center' }}>
        <Paper sx={{ p: 2, bgcolor: 'background.default' }}>
          <Typography variant="caption" color="text.secondary">{t('web.portal.story.plant')}</Typography>
          <Typography variant="h3">{demoSnapshot.constraint.plant}</Typography>
        </Paper>
        <Box aria-hidden sx={{ height: 22, ml: 3, borderLeft: 2, borderColor: 'primary.main' }} />
        <Paper sx={{ p: 2, bgcolor: 'background.default' }}>
          <Typography variant="caption" color="text.secondary">{t('web.portal.story.line')}</Typography>
          <Typography variant="h3">{demoSnapshot.constraint.line}</Typography>
        </Paper>
        <Box>
          <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'baseline', mb: 1 }}>
            <Typography variant="body2" color="text.secondary">{t('web.portal.story.line_gap_share')}</Typography>
            <Typography sx={{ fontSize: '2rem', fontWeight: 700, color: 'primary.main' }}>{pct(demoSnapshot.constraint.lineGapShare)}</Typography>
          </Stack>
          <Box sx={{ height: 10, borderRadius: 5, bgcolor: 'background.default', overflow: 'hidden' }}>
            <Box sx={{ height: '100%', width: pct(demoSnapshot.constraint.lineGapShare), bgcolor: 'primary.main', borderRadius: 5 }} />
          </Box>
        </Box>
      </Stack>}

      {step === 'scenario' && <Grid container spacing={2} sx={{ flex: 1, alignItems: 'stretch' }}>
        {([
          { id: 'baseline', data: baseline, color: 'primary.main' },
          { id: 'changed', data: changed, color: 'warning.main' },
        ] as const).map(({ id, data, color }) => (
          <Grid key={id} size={{ xs: 6 }}>
            <Paper sx={{ p: { xs: 1.5, md: 2.5 }, height: '100%', bgcolor: 'background.default',
              display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 2 }}>
              <Typography variant="body2" sx={{ fontWeight: 700 }}>{t(`web.portal.story.${id}`)}</Typography>
              <Box>
                <Typography variant="caption" color="text.secondary">{t('web.portal.story.fulfillment')}</Typography>
                <Typography sx={{ fontSize: { xs: '1.7rem', md: '2.5rem' }, fontWeight: 750, color }}>{pct(data.fulfillment)}</Typography>
                <Box sx={{ height: 8, borderRadius: 4, bgcolor: 'background.paper', overflow: 'hidden' }}>
                  <Box sx={{ width: pct(data.fulfillment), height: '100%', bgcolor: color }} />
                </Box>
              </Box>
              <Box>
                <Typography variant="caption" color="text.secondary">{t('web.portal.story.at_risk')}</Typography>
                <Typography sx={{ fontSize: '1.55rem', fontWeight: 700 }}>{data.atRisk}</Typography>
              </Box>
            </Paper>
          </Grid>
        ))}
      </Grid>}
    </Paper>
  )
}

/** Three scroll-activated scenes; all illustrations are local and use the validated synthetic snapshot. */
export default function ScrollStory() {
  const { t } = useTranslation()
  const reduceMotion = useMediaQuery('(prefers-reduced-motion: reduce)')
  const sections = useRef<(HTMLElement | null)[]>([])
  const [active, setActive] = useState(0)
  const [seen, setSeen] = useState<ReadonlySet<number>>(() =>
    typeof window !== 'undefined' && !('IntersectionObserver' in window)
      ? new Set(STEPS.map((_, index) => index)) : new Set())

  useEffect(() => {
    const nodes = sections.current.filter((node): node is HTMLElement => node !== null)
    if (!('IntersectionObserver' in window)) return
    const observer = new IntersectionObserver(() => {
      const mid = window.innerHeight / 2
      const visible = nodes.map((node, index) => {
        const rect = node.getBoundingClientRect()
        return { index, distance: Math.abs((rect.top + rect.bottom) / 2 - mid),
          inView: rect.bottom > window.innerHeight * .2 && rect.top < window.innerHeight * .8 }
      }).filter((item) => item.inView).sort((a, b) => a.distance - b.distance)
      if (visible.length === 0) return
      const next = visible[0].index
      setActive(next)
      setSeen((previous) => previous.has(next) ? previous : new Set([...previous, next]))
    }, { rootMargin: '-20% 0px -20% 0px', threshold: [0, .25, .5, .75] })
    nodes.forEach((node) => observer.observe(node))
    return () => observer.disconnect()
  }, [])

  const replay = () => {
    sections.current[0]?.scrollIntoView({ behavior: 'auto', block: 'center' })
    sections.current[0]?.querySelector('h3')?.focus({ preventScroll: true })
    setActive(0)
    setSeen(new Set())
    requestAnimationFrame(() => setSeen(new Set([0])))
  }

  return (
    <Box component="section" aria-labelledby="portal-story-title" sx={{ mt: { xs: 7, md: 10 } }}>
      <Typography id="portal-story-title" component="h2" sx={{ fontSize: { xs: '1.65rem', md: '2rem' }, fontWeight: 700, mb: 2 }}>
        {t('web.portal.story.title')}
      </Typography>
      <Grid container spacing={{ xs: 0, md: 5 }}>
        <Grid size={{ xs: 12, md: 5 }}>
          {STEPS.map((step, index) => (
            <Box key={step} component="section" ref={(node: HTMLElement | null) => { sections.current[index] = node }}
              aria-labelledby={`portal-story-${step}`} className={`story-step ${active === index ? 'is-current' : ''}`}
              sx={{ minHeight: { xs: 'auto', md: '72vh' }, display: 'flex', alignItems: 'center',
                py: { xs: 4, md: 0 }, scrollMarginTop: 88 }}>
              <Box sx={{ width: '100%' }}>
                <Typography variant="overline" sx={{ color: 'primary.main', fontWeight: 700, letterSpacing: '.12em' }}>
                  {String(index + 1).padStart(2, '0')} / 03
                </Typography>
                <Typography id={`portal-story-${step}`} component="h3" tabIndex={-1}
                  sx={{ fontSize: { xs: '1.9rem', md: '2.7rem' }, fontWeight: 750, lineHeight: 1.2,
                    letterSpacing: '-.035em', maxWidth: 370 }}>
                  {t(`web.portal.story.${step}.title`)}
                </Typography>
                <Box sx={{ display: { xs: 'block', md: 'none' }, mt: 3 }}>
                  <StoryVisual step={step} mobile active={seen.has(index) || reduceMotion} />
                </Box>
              </Box>
            </Box>
          ))}
        </Grid>
        <Grid size={{ xs: 12, md: 7 }} sx={{ display: { xs: 'none', md: 'block' } }}>
          <Box sx={{ position: 'sticky', top: 96, height: 'min(540px, calc(100vh - 120px))', minHeight: 440 }}>
            {STEPS.map((step, index) => <StoryVisual key={step} step={step} active={seen.size > 0 && active === index} />)}
          </Box>
        </Grid>
      </Grid>
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5} sx={{ alignItems: { sm: 'center' }, mt: 1, mb: 4 }}>
        <Button component={Link} to="/overview" variant="contained" endIcon={<ArrowForwardRoundedIcon />}>
          {t('web.portal.story.open_control')}
        </Button>
        <Button onClick={replay} startIcon={<ReplayRoundedIcon />} sx={{ alignSelf: { xs: 'flex-start', sm: 'auto' } }}>
          {t(reduceMotion ? 'web.portal.story.back_to_start' : 'web.portal.story.replay')}
        </Button>
      </Stack>
    </Box>
  )
}
