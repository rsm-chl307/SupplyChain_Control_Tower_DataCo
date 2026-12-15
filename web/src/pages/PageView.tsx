import { Alert, Box, Typography } from '@mui/material'
import { useTranslation } from 'react-i18next'
import type { PageDef } from './pages'
import { titleKey } from './pages'

/** Page frame with title and subtitle; content arrives in phases W1–W3. */
export default function PageView({ page }: { page: PageDef }) {
  const { t } = useTranslation()
  return (
    <Box component="section" aria-labelledby={`page-${page.id}`}>
      <Typography id={`page-${page.id}`} variant="h1" sx={{ mb: 0.5 }}>{t(titleKey(page.id))}</Typography>
      <Typography color="text.secondary" sx={{ mb: 3 }}>{t(page.subtitleKey)}</Typography>
      <Alert severity="info" variant="outlined">{t('web.placeholder', { phase: page.phase })}</Alert>
    </Box>
  )
}
