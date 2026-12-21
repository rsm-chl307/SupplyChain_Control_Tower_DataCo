import { Box, Button, Divider, MenuItem, Select, Stack, Typography } from '@mui/material'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { LOCALES, setLocale, type Locale } from '../i18n'
import PageHeader from '../components/PageHeader'

const NAMES: Record<Locale, string> = { 'zh-TW': '繁體中文', en: 'English' }

/** Browser-local display preferences only; business risk thresholds stay on Product Risk. */
export default function SettingsPage({ mode, onToggleMode }: { mode: 'light' | 'dark'; onToggleMode: () => void }) {
  const { t, i18n } = useTranslation()
  const [reset, setReset] = useState(false)
  const resetViews = () => {
    try { for (const key of Object.keys(localStorage)) if (key.startsWith('ct.view.v1.')) localStorage.removeItem(key) }
    catch { /* no saved preferences when browser storage is unavailable */ }
    setReset(true)
  }
  return <Box component="section" sx={{ maxWidth: 760 }}>
    <PageHeader id="page-settings" title={t('web.ia.settings')} subtitle={t('web.ia.settings_intro')} />
    <Stack spacing={2.5} sx={{ mt: 3 }}>
      <Box><Typography component="h2" variant="h2" sx={{ mb: 1 }}>{t('web.ia.language')}</Typography>
        <Select size="small" value={i18n.language as Locale} onChange={(event) => setLocale(event.target.value as Locale)}
          inputProps={{ 'aria-label': t('web.ia.language') }} sx={{ minWidth: 180 }}>
          {LOCALES.map((locale) => <MenuItem key={locale} value={locale}>{NAMES[locale]}</MenuItem>)}
        </Select>
      </Box>
      <Divider />
      <Box><Typography component="h2" variant="h2" sx={{ mb: 1 }}>{t('web.ia.appearance')}</Typography>
        <Button variant="outlined" onClick={onToggleMode}>{t(mode === 'dark' ? 'web.ia.switch_light' : 'web.ia.switch_dark')}</Button>
      </Box>
      <Divider />
      <Box><Typography component="h2" variant="h2" sx={{ mb: 1 }}>{t('web.ia.view_preferences')}</Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>{t('web.ia.local_scope')}</Typography>
        <Button variant="outlined" onClick={resetViews}>{t('web.ia.reset_all_views')}</Button>
        {reset && <Typography role="status" variant="body2" sx={{ mt: 1 }}>{t('web.ia.reset_after_reload')}</Typography>}
      </Box>
    </Stack>
  </Box>
}
