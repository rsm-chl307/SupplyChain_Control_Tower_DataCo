import DarkModeIcon from '@mui/icons-material/DarkMode'
import FactoryOutlinedIcon from '@mui/icons-material/FactoryOutlined'
import HelpOutlineIcon from '@mui/icons-material/HelpOutlined'
import ManageSearchIcon from '@mui/icons-material/ManageSearch'
import SettingsOutlinedIcon from '@mui/icons-material/SettingsOutlined'
import LightModeIcon from '@mui/icons-material/LightMode'
import MenuIcon from '@mui/icons-material/Menu'
import AutoAwesomeIcon from '@mui/icons-material/AutoAwesome'
import CloseIcon from '@mui/icons-material/Close'
import {
  Box, Button, Chip, Drawer, IconButton, List, ListItemButton, ListItemIcon, ListItemText, MenuItem, Select,
  Stack, Tooltip, Typography, useMediaQuery,
} from '@mui/material'
import { useTheme } from '@mui/material/styles'
import { useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useEffect, useRef, useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useLocation } from 'react-router-dom'
import { api, retryTransientGet } from '../api/client'
import { planKeys, type PlanSummary } from '../api/plan'
import { LOCALES, setLocale, type Locale } from '../i18n'
import { PAGES, navKey } from '../pages/pages'
import { useViewFocus } from '../lib/useViewFocus'
import { TOKENS } from '../theme'
import { ErrorBoundary } from './ErrorBoundary'
import GuideDrawer from './GuideDrawer'
import PageOrientation from './PageOrientation'
import ContextBack from './ContextBack'
import SpecGuardShell from './specguard/SpecGuardShell'

const CopilotPanel = lazy(() => import('./copilot/CopilotPanel'))
const SIDEBAR_WIDTH = 252
const COPILOT_WIDTH = 408
const COPILOT_PAGES = new Set(['/overview', '/thisweek', '/scenarios', '/risks', '/capacity', '/investigation', '/materials'])
const COPILOT_KEY = 'ct.copilot.open'
const SLIDE = '.26s cubic-bezier(.4, 0, .2, 1)'
const LOCALE_NAMES: Record<Locale, string> = { 'zh-TW': '繁體中文', en: 'English' }
const page = (id: string) => PAGES.find((item) => item.id === id)!

interface Props { mode: 'light' | 'dark'; onToggleMode: () => void; children: ReactNode }

/** Existing routes grouped by the job they support. */
function WorkspaceNav({ scenario, pathname, onNavigate }: {
  scenario: string | null; pathname: string; onNavigate: () => void
}) {
  const { t } = useTranslation()
  const withScenario = (path: string, extra?: Record<string, string>) => {
    const params = new URLSearchParams(extra)
    if (scenario) params.set('scenario', scenario)
    return `${path}${params.size ? `?${params}` : ''}`
  }
  const groups = [
    { title: 'web.ia.group.workspace', items: [
      { id: 'overview', label: navKey('overview'), icon: page('overview').icon, to: withScenario('/overview'), active: pathname === '/overview' },
      { id: 'thisweek', label: 'web.ia.action_center', icon: page('thisweek').icon, to: withScenario('/thisweek'), active: pathname === '/thisweek' },
    ] },
    { title: 'web.ia.group.monitoring', items: [
      { id: 'risks', label: 'nav.product_risk', icon: page('risks').icon, to: withScenario('/risks'), active: pathname === '/risks' },
      { id: 'investigation', label: 'nav.root_cause_investigation', icon: ManageSearchIcon, to: withScenario('/investigation'), active: pathname === '/investigation' },
      { id: 'capacity', label: 'web.workspace.capacity', icon: FactoryOutlinedIcon, to: withScenario('/capacity'), active: pathname === '/capacity' },
      { id: 'materials', label: 'web.ia.material_risk', icon: page('materials').icon, to: withScenario('/materials'), active: pathname === '/materials' },
    ] },
    { title: 'web.ia.group.planning', items: [
      { id: 'scenarios', label: 'web.ia.scenario_planning', icon: page('scenarios').icon, to: withScenario('/scenarios'), active: pathname === '/scenarios' },
    ] },
    { title: 'web.ia.group.configuration', items: [
      { id: 'data', label: 'web.ia.data_quality', icon: page('data').icon, to: '/data', active: pathname === '/data' },
      { id: 'settings', label: 'web.ia.settings', icon: SettingsOutlinedIcon, to: '/settings', active: pathname === '/settings' },
      { id: 'guide', label: 'web.ia.guide', icon: HelpOutlineIcon, to: '/guide', active: pathname === '/guide' },
    ] },
  ]
  return <Box component="nav" aria-label={t('shell.nav.label')} sx={{ flex: 1, overflowY: 'auto', px: 1.5, pb: 2 }}>
    {groups.map((group) => <Box key={group.title} sx={{ mt: 3 }}>
      <Typography variant="overline" sx={{ display: 'block', px: 1.25, mb: 0.5, color: 'text.secondary', fontSize: '.68rem', fontWeight: 700, letterSpacing: '.13em' }}>
        {t(group.title)}
      </Typography>
      <List dense disablePadding>{group.items.map(({ id, label, icon: Icon, to, active }) => <ListItemButton
        key={id} component={Link} to={to} selected={active} aria-current={active ? 'page' : undefined} onClick={onNavigate}
        sx={{ minHeight: 43, mb: 0.25, px: 1.25, borderRadius: 1, color: active ? 'primary.main' : 'text.secondary',
          borderLeft: '2px solid', borderColor: active ? 'primary.main' : 'transparent',
          '&.Mui-selected': { bgcolor: 'action.selected', color: 'text.primary' },
          '&.Mui-selected:hover': { bgcolor: 'action.selected' }, '&:hover': { bgcolor: 'action.hover', color: 'text.primary' } }}>
        <ListItemIcon sx={{ minWidth: 34, color: active ? 'primary.main' : 'inherit' }}><Icon fontSize="small" /></ListItemIcon>
        <ListItemText primary={t(label)}
          slotProps={{ primary: { sx: { fontSize: '.84rem', fontWeight: active ? 650 : 500 } } }} />
      </ListItemButton>)}</List>
    </Box>)}
  </Box>
}

export default function AppShell({ mode, onToggleMode, children }: Props) {
  const { t, i18n } = useTranslation()
  const { pathname, search } = useLocation()
  const isPortal = pathname === '/'
  const isSpecGuard = pathname === '/specguard' || pathname.startsWith('/specguard/')
  const viewKey = pathname
  const previousView = useRef(viewKey)
  useEffect(() => {
    if (previousView.current !== viewKey) {
      window.scrollTo(0, 0)
      previousView.current = viewKey
    }
  }, [viewKey])
  const [guide, setGuide] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  // The Copilot stands beside the page on a wide screen and covers it on a small one. Once opened it stays mounted.
  const theme = useTheme()
  const wide = useMediaQuery(theme.breakpoints.up('lg'))
  const roomForMenu = useMediaQuery(theme.breakpoints.up('xl'))
  const [copilotOpen, setCopilotOpen] = useState(() => sessionStorage.getItem(COPILOT_KEY) === '1')
  const [copilotUsed, setCopilotUsed] = useState(copilotOpen)
  const showCopilot = (open: boolean) => {
    setCopilotOpen(open)
    if (open) setCopilotUsed(true)
    sessionStorage.setItem(COPILOT_KEY, open ? '1' : '0')
  }
  useViewFocus()
  const version = useQuery({ queryKey: ['version'], queryFn: api.version, retry: 1, staleTime: Infinity, enabled: !isPortal && !isSpecGuard })
  const needsPlan = !isSpecGuard && !['/', '/settings', '/guide'].includes(pathname)
  const plan = useQuery({ queryKey: planKeys.summary, queryFn: () => api.get<PlanSummary>('/api/plan'), enabled: needsPlan,
    retry: retryTransientGet, retryDelay: (attempt) => Math.min(500 * 2 ** attempt, 1500) })

  if (isPortal) return <Box component="main" sx={{ minHeight: '100vh' }}><ErrorBoundary>{children}</ErrorBoundary></Box>
  // SpecGuard is a separate product: its own header, no plan and no Control Tower navigation.
  if (isSpecGuard) return <SpecGuardShell mode={mode} onToggleMode={onToggleMode}><ErrorBoundary>{children}</ErrorBoundary></SpecGuardShell>

  const currentId = PAGES.find((item) => pathname === `/${item.id}`)?.id
  const title = pathname === '/settings' ? t('web.ia.settings') : pathname === '/guide' ? t('web.ia.guide')
    : pathname === '/capacity' ? t('web.workspace.capacity') : pathname === '/investigation' ? t('nav.root_cause_investigation')
    : pathname === '/risks' ? t('web.risks.monitor_title')
    : currentId ? t(navKey(currentId)) : t('web.workspace.title')
  const wantedScenario = new URLSearchParams(search).get('scenario')
  const currentScenario = wantedScenario && plan.data?.scenarios?.includes(wantedScenario) ? wantedScenario : plan.data?.scenarios?.[0] ?? null
  const dataStatus = plan.isError && !plan.data ? t('web.workspace.status.error')
    : !plan.data ? t('web.workspace.status.loading') : !plan.data.loaded ? t('web.workspace.status.empty')
    : plan.data.data_mode === 'USER_DATA' ? t('web.workspace.status.uploaded')
      : plan.data.data_mode === 'SYNTHETIC_DEMO' ? t('web.workspace.status.demo') : t('web.workspace.status.loaded')
  const copilotHere = COPILOT_PAGES.has(pathname) && Boolean(plan.data?.loaded)
  const copilotShown = copilotOpen && copilotHere
  const docked = copilotShown && wide
  const menuShown = !docked || roomForMenu  // Between lg and xl the page needs the space of the menu.
  const menuButton = { xs: 'inline-flex', lg: menuShown ? 'none' : 'inline-flex' }
  const navProps = { scenario: currentScenario, pathname, onNavigate: () => setMobileOpen(false) }
  const sidebar = <Stack sx={{ width: SIDEBAR_WIDTH, height: '100%', bgcolor: TOKENS[mode].sidebar, borderRight: 1, borderColor: 'divider' }}>
    <Box component={Link} to="/" onClick={() => setMobileOpen(false)} sx={{ display: 'flex', alignItems: 'center', gap: 1.25,
      minHeight: 76, px: 2.5, color: 'text.primary', textDecoration: 'none', borderBottom: 1, borderColor: 'divider' }}>
      <Box aria-hidden sx={{ width: 29, height: 29, flex: 'none', borderRadius: 1, border: 1, borderColor: 'primary.main',
        color: 'primary.main', display: 'grid', placeItems: 'center', fontWeight: 750, fontSize: '.9rem' }}>S</Box>
      <Box sx={{ minWidth: 0 }}><Typography sx={{ fontSize: '.82rem', fontWeight: 750, lineHeight: 1.2 }}>Supply Chain</Typography>
        <Typography sx={{ fontSize: '.82rem', fontWeight: 750, lineHeight: 1.2 }}>Control Tower</Typography></Box>
    </Box>
    <WorkspaceNav {...navProps} />
    <Box sx={{ px: 2.5, py: 2, borderTop: 1, borderColor: 'divider' }}>
      <Typography variant="caption" color="text.secondary">{version.data
        ? t('web.footer.version', { commit: version.data.commit, engine: version.data.engine_schema })
        : version.isError ? t('web.footer.offline') : t('web.loading')}</Typography>
    </Box>
  </Stack>

  return <Box sx={{ minHeight: '100vh', bgcolor: 'background.default' }}>
    <Box sx={{ display: { xs: 'none', lg: 'block' }, position: 'fixed', top: 0, bottom: 0, left: 0, zIndex: 1100,
      transform: menuShown ? 'none' : `translateX(-${SIDEBAR_WIDTH}px)`, visibility: menuShown ? 'visible' : 'hidden',
      transition: `transform ${SLIDE}, visibility .26s`, '@media (prefers-reduced-motion: reduce)': { transition: 'none' } }}>
      {sidebar}
    </Box>
    <Drawer open={mobileOpen} onClose={() => setMobileOpen(false)} sx={{ display: { lg: menuShown ? 'none' : 'block' } }}
      slotProps={{ paper: { sx: { width: SIDEBAR_WIDTH } } }}>
      <IconButton onClick={() => setMobileOpen(false)} aria-label={t('web.workspace.menu.close')}
        sx={{ position: 'absolute', top: 17, right: 10, zIndex: 1 }}><CloseIcon /></IconButton>
      {sidebar}
    </Drawer>
    <Box sx={{ ml: { lg: menuShown ? `${SIDEBAR_WIDTH}px` : 0 }, mr: { lg: docked ? `${COPILOT_WIDTH}px` : 0 }, minWidth: 0,
      '--view-focus': theme.palette.primary.main, transition: `margin ${SLIDE}`, '@media (prefers-reduced-motion: reduce)': { transition: 'none' } }}>
      <Box component="header" sx={{ position: 'sticky', top: 0, zIndex: 1000, bgcolor: 'background.paper', borderBottom: 1, borderColor: 'divider' }}>
        <Stack direction="row" spacing={{ xs: 1, sm: 2 }} sx={{ alignItems: 'center', minHeight: 66, px: { xs: 2, md: 3 }, flexWrap: 'wrap', py: 1 }}>
          <IconButton onClick={() => setMobileOpen(true)} aria-label={t('web.workspace.menu.open')}
            sx={{ display: menuButton }}><MenuIcon /></IconButton>
          <Box sx={{ flex: 1, minWidth: 120 }}><Typography variant="caption" color="text.secondary" sx={{ display: { xs: 'none', sm: 'block' } }}>
            {t('web.workspace.title')} / {title}</Typography><Typography sx={{ fontWeight: 700, fontSize: '.93rem' }}>{title}</Typography></Box>
          {copilotHere && <Button size="small" variant={copilotShown ? 'contained' : 'outlined'} startIcon={<AutoAwesomeIcon />}
            onClick={() => showCopilot(!copilotOpen)} aria-expanded={copilotShown} aria-label={t('web.copilot.title')}
            sx={{ whiteSpace: 'nowrap', minHeight: 32 }}>{t('web.copilot.panel.button')}</Button>}
          {needsPlan && <Chip size="small" variant="outlined" label={dataStatus} color={plan.isError ? 'error' : plan.data?.data_mode === 'SYNTHETIC_DEMO' ? 'warning' : 'default'} />}
          <Select size="small" value={i18n.language as Locale} onChange={(e) => setLocale(e.target.value as Locale)}
            inputProps={{ 'aria-label': t('web.lang.label') }} sx={{ minWidth: 82, fontSize: '.76rem' }}>
            {LOCALES.map((locale) => <MenuItem key={locale} value={locale}>{LOCALE_NAMES[locale]}</MenuItem>)}
          </Select>
          <PageOrientation key={pathname} pathname={pathname} />
          <Tooltip title={t('guide.entry')}><IconButton onClick={() => setGuide(true)} aria-label={t('guide.entry')}><HelpOutlineIcon fontSize="small" /></IconButton></Tooltip>
          <Tooltip title={t('web.theme.toggle')}><IconButton onClick={onToggleMode} aria-label={t('web.theme.toggle')}>
            {mode === 'dark' ? <LightModeIcon fontSize="small" /> : <DarkModeIcon fontSize="small" />}
          </IconButton></Tooltip>
        </Stack>
      </Box>
      <GuideDrawer open={guide} onClose={() => setGuide(false)} />
      <Box component="main" sx={{ maxWidth: 1500, mx: 'auto', px: { xs: 2, sm: 3, xl: 4 }, py: { xs: 3, md: 4 }, minHeight: 'calc(100vh - 66px)' }}>
        <ContextBack />
        <ErrorBoundary>{children}</ErrorBoundary>
      </Box>
    </Box>
    {copilotUsed && plan.data?.loaded && <Box data-testid="copilot-dock" aria-hidden={!copilotShown} inert={!copilotShown}
      sx={{ position: 'fixed', top: 0, right: 0, bottom: 0, zIndex: 1200, width: { xs: '100%', sm: COPILOT_WIDTH },
        pointerEvents: copilotShown ? 'auto' : 'none', borderLeft: { sm: 1 }, borderColor: { sm: 'divider' },
        transform: copilotShown ? 'none' : 'translateX(102%)', visibility: copilotShown ? 'visible' : 'hidden',
        transition: `transform ${SLIDE}, visibility .26s`, '@media (prefers-reduced-motion: reduce)': { transition: 'none' } }}>
      <Suspense fallback={null}>
        <CopilotPanel runId={plan.data.run_id} scenarios={plan.data.scenarios ?? []} pageScenario={currentScenario ?? ''}
          docked={wide} open={copilotShown} onClose={() => showCopilot(false)} />
      </Suspense>
    </Box>}
  </Box>
}
