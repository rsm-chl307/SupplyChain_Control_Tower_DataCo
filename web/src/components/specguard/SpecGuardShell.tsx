import ArrowBackRoundedIcon from '@mui/icons-material/ArrowBackRounded'
import DarkModeIcon from '@mui/icons-material/DarkMode'
import LightModeIcon from '@mui/icons-material/LightMode'
import FactCheckOutlinedIcon from '@mui/icons-material/FactCheckOutlined'
import { Box, Button, IconButton, Stack, Tooltip, Typography } from '@mui/material'
import { useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useLocation } from 'react-router-dom'
import { setLocale } from '../../i18n'
import { useGoUp } from '../../lib/navigation'
import AccountMenu from './AccountMenu'

const SETTINGS = '/specguard/settings'
/** The start page of either version, without an open document. */
const isStart = (address: string) => address === '/specguard' || address === '/specguard/ai'
const isSettingsList = (address: string) => address.startsWith(SETTINGS) && !address.includes('setup=')

/** Page frame of SpecGuard. */
export default function SpecGuardShell({ mode, onToggleMode, children }: { mode: 'light' | 'dark'; onToggleMode: () => void; children: ReactNode }) {
  const { t, i18n } = useTranslation()
  const en = i18n.language === 'en'
  const [visit, setVisit] = useState(0) // a new number after signing out starts the page afresh
  const { pathname, search } = useLocation()
  const { linkUp } = useGoUp()
  const query = new URLSearchParams(search)
  // The arrow leads one level up: document or settings to the start page, setup to the settings, start page to the products.
  let up = { label: t('sg.back'), link: linkUp('/') }
  if (pathname === SETTINGS && query.has('setup')) up = { label: t('sg.set.backToList'), link: linkUp(SETTINGS, isSettingsList) }
  else if (pathname === SETTINGS) up = { label: t('sg.set.back'), link: linkUp('/specguard', isStart) }
  else if (query.has('doc')) up = { label: t('sg.set.back'), link: linkUp(pathname) }
  return <Box sx={{ minHeight: '100vh', bgcolor: 'background.default' }}>
    <Box component="header" sx={{ bgcolor: 'background.paper', borderBottom: 1, borderColor: 'divider' }}>
      <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center', maxWidth: 1500, mx: 'auto', minHeight: 66, px: { xs: 2, sm: 3, xl: 4 } }}>
        <Tooltip title={up.label}><IconButton component={Link} {...up.link} aria-label={up.label} edge="start"><ArrowBackRoundedIcon fontSize="small" /></IconButton></Tooltip>
        <FactCheckOutlinedIcon sx={{ color: 'primary.main', fontSize: 21 }} aria-hidden />
        <Box sx={{ flex: 1, minWidth: 0 }}>
          <Typography variant="caption" color="textSecondary" noWrap sx={{ display: 'block', lineHeight: 1.15 }}>Operations Intelligence /</Typography>
          <Typography sx={{ fontWeight: 700, lineHeight: 1.25 }}>{t('sg.title')}</Typography>
        </Box>
        <Button color="inherit" size="small" onClick={() => setLocale(en ? 'zh-TW' : 'en')} aria-label={t('web.landing.language')}>{en ? '繁中' : 'EN'}</Button>
        <Tooltip title={t('web.theme.toggle')}><IconButton onClick={onToggleMode} aria-label={t('web.theme.toggle')}>
          {mode === 'dark' ? <LightModeIcon fontSize="small" /> : <DarkModeIcon fontSize="small" />}
        </IconButton></Tooltip>
        <AccountMenu onSignedOut={() => setVisit((n) => n + 1)} />
      </Stack>
    </Box>
    <Box key={visit} component="main" sx={{ maxWidth: 1500, mx: 'auto', px: { xs: 2, sm: 3, xl: 4 }, py: { xs: 2.5, md: 3.5 } }}>{children}</Box>
  </Box>
}
