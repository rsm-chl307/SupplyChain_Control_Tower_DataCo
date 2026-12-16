import DarkModeIcon from '@mui/icons-material/DarkMode'
import HelpOutlineIcon from '@mui/icons-material/HelpOutlined'
import LightModeIcon from '@mui/icons-material/LightMode'
import {
  AppBar, Box, Button, Container, IconButton, MenuItem, Select, Tab, Tabs, Toolbar, Tooltip, Typography,
} from '@mui/material'
import { useQuery } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useLocation } from 'react-router-dom'
import { api } from '../api/client'
import { LOCALES, setLocale, type Locale } from '../i18n'
import { PAGES, navKey } from '../pages/pages'
import { ErrorBoundary } from './ErrorBoundary'
import GuideDrawer from './GuideDrawer'

const LOCALE_NAMES: Record<Locale, string> = { 'zh-TW': '繁體中文', en: 'English' }

interface Props { mode: 'light' | 'dark'; onToggleMode: () => void; children: ReactNode }

export default function AppShell({ mode, onToggleMode, children }: Props) {
  const { t, i18n } = useTranslation()
  const { pathname } = useLocation()
  const current = PAGES.find((p) => pathname === `/${p.id}`)?.id ?? false
  const version = useQuery({ queryKey: ['version'], queryFn: api.version, retry: 1, staleTime: Infinity })
  const [guide, setGuide] = useState(false)

  return (
    <Box sx={{ minHeight: '100vh', display: 'flex', flexDirection: 'column', bgcolor: 'background.default' }}>
      <AppBar position="sticky" sx={{ borderBottom: 1, borderColor: 'divider', bgcolor: 'background.paper' }}>
        <Toolbar sx={{ gap: { xs: 1, md: 2 }, minHeight: { xs: 56 }, flexWrap: { xs: 'wrap', md: 'nowrap' } }}>
          <Box component={Link} to="/overview" sx={{ display: 'flex', alignItems: 'center', gap: 1.25, color: 'text.primary', textDecoration: 'none', flex: { xs: 1, md: 'none' } }}>
            <Box aria-hidden sx={{ width: 26, height: 26, borderRadius: 1, bgcolor: 'primary.main' }} />
            <Typography component="span" sx={{ fontWeight: 700, fontSize: '1.2rem', whiteSpace: 'nowrap' }}>{t('shell.brand')}</Typography>
          </Box>
          <Tabs
            value={current} variant="scrollable" scrollButtons="auto" aria-label={t('shell.nav.label')}
            sx={{ flex: { md: 1 }, minWidth: 0, order: { xs: 3, md: 0 }, flexBasis: { xs: '100%', md: 'auto' } }}
          >
            {PAGES.map(({ id, icon: Icon }) => (
              <Tab key={id} value={id} component={Link} to={`/${id}`} label={t(navKey(id))}
                   icon={<Icon fontSize="small" />} iconPosition="start" />
            ))}
          </Tabs>
          <Button size="small" startIcon={<HelpOutlineIcon />} onClick={() => setGuide(true)} sx={{ flex: 'none', whiteSpace: 'nowrap' }}>
            {t('guide.entry')}</Button>
          <Select
            size="small" value={i18n.language as Locale} onChange={(e) => setLocale(e.target.value as Locale)}
            inputProps={{ 'aria-label': t('web.lang.label') }} sx={{ flex: 'none' }}
          >
            {LOCALES.map((l) => <MenuItem key={l} value={l}>{LOCALE_NAMES[l]}</MenuItem>)}
          </Select>
          <Tooltip title={t('web.theme.toggle')}>
            <IconButton onClick={onToggleMode} aria-label={t('web.theme.toggle')}>
              {mode === 'dark' ? <LightModeIcon /> : <DarkModeIcon />}
            </IconButton>
          </Tooltip>
        </Toolbar>
      </AppBar>
      <GuideDrawer open={guide} onClose={() => setGuide(false)} />
      <Container component="main" maxWidth="lg" sx={{ flex: 1, py: 4 }}>
        <ErrorBoundary>{children}</ErrorBoundary>
      </Container>
      <Box component="footer" sx={{ py: 2, textAlign: 'center', color: 'text.secondary', fontSize: '0.8rem' }}>
        {version.data
          ? t('web.footer.version', { commit: version.data.commit, engine: version.data.engine_schema })
          : version.isError ? t('web.footer.offline') : t('web.loading')}
      </Box>
    </Box>
  )
}
