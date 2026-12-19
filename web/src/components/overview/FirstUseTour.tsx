import CloseIcon from '@mui/icons-material/Close'
import { Box, Button, Stack, Typography } from '@mui/material'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useSearchParams } from 'react-router-dom'
import { TOUR_EVENT, TOUR_KEY } from './tour'

/** Compact first-use path; dismissed for this browser session and reopenable from the guide. */
export default function FirstUseTour({ onClose }: { onClose?: () => void }) {
  const { t } = useTranslation()
  const [params] = useSearchParams()
  const [closed, setClosed] = useState(() => sessionStorage.getItem(TOUR_KEY) === '1')
  useEffect(() => {
    const reopen = () => setClosed(false)
    window.addEventListener(TOUR_EVENT, reopen)
    return () => window.removeEventListener(TOUR_EVENT, reopen)
  }, [])
  if (closed) return null
  const scenario = params.get('scenario')
  const suffix = scenario ? `?scenario=${encodeURIComponent(scenario)}` : ''
  const steps = [
    { n: 1, to: null },
    { n: 2, to: `/investigation${suffix}` },
    { n: 3, to: `/scenarios${scenario ? `?scenario=${encodeURIComponent(scenario)}` : ''}` },
  ]
  return <Box>
    <Stack direction="row" sx={{ alignItems: 'center', justifyContent: 'space-between', mb: 1, gap: 1 }}>
      <Typography component="h2" variant="h4">{t('tour.title')}</Typography>
      <Button size="small" startIcon={<CloseIcon />} onClick={() => { sessionStorage.setItem(TOUR_KEY, '1'); setClosed(true); onClose?.() }}>{t('tour.close')}</Button>
    </Stack>
    <Stack direction={{ xs: 'column', md: 'row' }} spacing={{ xs: 0.5, md: 2 }} sx={{ justifyContent: 'space-between' }}>
      {steps.map(({ n, to }) => <Box key={n} sx={{ flex: 1 }}>
        {to ? <Typography component={Link} to={to} variant="body2" sx={{ color: 'primary.main', textDecoration: 'none', '&:hover': { textDecoration: 'underline' } }}>
          {n}. {t(`tour.step${n}.title`)}
        </Typography> : <Typography variant="body2" color="text.secondary">{n}. {t(`tour.step${n}.title`)}</Typography>}
      </Box>)}
    </Stack>
  </Box>
}
