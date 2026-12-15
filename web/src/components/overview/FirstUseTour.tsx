import CloseIcon from '@mui/icons-material/Close'
import { Button, Grid, Paper, Stack, Typography } from '@mui/material'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'

const KEY = 'ct.tourClosed'

/** First-use card (planner/buyer WP-7): three steps; closed for the rest of the browser session. */
export default function FirstUseTour() {
  const { t } = useTranslation()
  const [closed, setClosed] = useState(() => sessionStorage.getItem(KEY) === '1')
  if (closed) return null
  return (
    <Paper sx={{ p: 2, mb: 2 }}>
      <Stack direction="row" sx={{ alignItems: 'center', justifyContent: 'space-between', mb: 1 }}>
        <Typography variant="h4" component="h2">{t('tour.title')}</Typography>
        <Button size="small" startIcon={<CloseIcon />} onClick={() => { sessionStorage.setItem(KEY, '1'); setClosed(true) }}>{t('tour.close')}</Button>
      </Stack>
      <Grid container spacing={2}>
        {[1, 2, 3].map((n) => (
          <Grid key={n} size={{ xs: 12, md: 4 }}>
            <Typography sx={{ fontWeight: 600 }}>{n}. {t(`tour.step${n}.title`)}</Typography>
            <Typography variant="body2" color="text.secondary">{t(`tour.step${n}.body`)}</Typography>
          </Grid>
        ))}
      </Grid>
    </Paper>
  )
}
