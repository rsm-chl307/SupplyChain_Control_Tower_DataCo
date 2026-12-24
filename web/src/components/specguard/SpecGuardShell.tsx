import ArrowBackRoundedIcon from '@mui/icons-material/ArrowBackRounded'
import DarkModeIcon from '@mui/icons-material/DarkMode'
import LightModeIcon from '@mui/icons-material/LightMode'
import FactCheckOutlinedIcon from '@mui/icons-material/FactCheckOutlined'
import { Box, Button, IconButton, Stack, Tooltip, Typography } from '@mui/material'
import { useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { setLocale } from '../../i18n'
import AccountMenu from './AccountMenu'

/** Page frame of SpecGuard. */
export default function SpecGuardShell({ mode, onToggleMode, children }: { mode: 'light' | 'dark'; onToggleMode: () => void; children: ReactNode }) {
  const { t, i18n } = useTranslation()
  const en = i18n.language === 'en'
  const [visit, setVisit] = useState(0) // a new number after signing out starts the page afresh
  return <Box sx={{ minHeight: '100vh', bgcolor: 'background.default' }}>
    <Box component="header" sx={{ bgcolor: 'background.paper', borderBottom: 1, borderColor: 'divider' }}>
      <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center', maxWidth: 1500, mx: 'auto', minHeight: 66, px: { xs: 2, sm: 3, xl: 4 } }}>
        <Tooltip title={t('sg.back')}><IconButton component={Link} to="/" aria-label={t('sg.back')} edge="start"><ArrowBackRoundedIcon fontSize="small" /></IconButton></Tooltip>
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
