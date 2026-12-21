import CloseIcon from '@mui/icons-material/Close'
import TourIcon from '@mui/icons-material/Tour'
import { Box, Button, Dialog, DialogActions, DialogContent, DialogTitle, IconButton, Stack, Typography } from '@mui/material'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useLocation } from 'react-router-dom'

const ROUTES = new Set(['overview', 'thisweek', 'risks', 'investigation', 'capacity', 'materials', 'scenarios', 'data', 'settings', 'guide'])
const STORAGE = 'ct.pageIntro.v1.'
function seen(page: string) {
  try { return localStorage.getItem(`${STORAGE}${page}`) === 'done' } catch { return false }
}

/** First-visit guide, separate from the full User Guide and reopenable from the page header. */
export default function PageOrientation({ pathname }: { pathname: string }) {
  const { t } = useTranslation()
  const { search } = useLocation()
  const page = pathname.slice(1)
  const [open, setOpen] = useState(() => ROUTES.has(page) &&
    (new URLSearchParams(search).get('intro') === '1' || !seen(page)))
  if (!ROUTES.has(page)) return null
  const close = () => {
    try { localStorage.setItem(`${STORAGE}${page}`, 'done') } catch { /* browser storage unavailable */ }
    setOpen(false)
  }
  return <>
    <Button size="small" variant="outlined" startIcon={<TourIcon fontSize="small" />} onClick={() => setOpen(true)}
      aria-label={t('web.ia.first_visit')} sx={{ whiteSpace: 'nowrap', minWidth: { xs: 40, sm: 'auto' }, px: { xs: 1, sm: 1.5 },
        '& .MuiButton-startIcon': { mr: { xs: 0, sm: 0.75 } } }}>
      <Box component="span" sx={{ display: { xs: 'none', sm: 'inline' } }}>{t('web.ia.first_visit')}</Box>
    </Button>
    <Dialog open={open} onClose={close} aria-labelledby={`page-orientation-${page}`} fullWidth maxWidth="sm"
      slotProps={{ paper: { sx: { mx: 2, border: 1, borderColor: 'divider' } } }}>
      <DialogTitle id={`page-orientation-${page}`} sx={{ pr: 6, pb: 0.5 }}>{t('web.ia.first_visit')}</DialogTitle>
      <IconButton aria-label={t('web.ia.dismiss')} onClick={close} sx={{ position: 'absolute', top: 12, right: 12 }}>
        <CloseIcon fontSize="small" />
      </IconButton>
      <DialogContent sx={{ pt: '8px !important' }}>
        <Typography sx={{ fontWeight: 600, mb: 2 }}>{t(`web.ia.intro.${page}.purpose`)}</Typography>
        <Stack spacing={1.25} component="ol" sx={{ pl: 2.5, m: 0, color: 'text.secondary' }}>
          <Typography component="li" variant="body2">{t(`web.ia.intro.${page}.action`)}</Typography>
          <Typography component="li" variant="body2">{t(`web.ia.intro.${page}.next`)}</Typography>
          {page === 'overview' && <Typography component="li" variant="body2">{t('web.ia.intro.overview.third')}</Typography>}
        </Stack>
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2.5 }}><Button variant="contained" onClick={close}>{t('web.ia.start')}</Button></DialogActions>
    </Dialog>
  </>
}
