import { Alert, Button, CssBaseline, LinearProgress, ThemeProvider } from '@mui/material'
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useMemo, useState, type ReactNode } from 'react'
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { ensureSession, retryTransientGet } from './api/client'
import AppShell from './components/AppShell'
import PlanGate from './components/PlanGate'
import NotFound from './pages/NotFound'
import PageView from './pages/PageView'
import PortalPage from './pages/PortalPage'
import { PAGES } from './pages/pages'
import { buildTheme } from './theme'

const MODE_KEY = 'ct.mode'
const BUILT = new Set(['overview', 'thisweek', 'scenarios', 'risks', 'capacity', 'investigation', 'materials', 'data'])
const SESSION_ROUTES = new Set(['/overview', '/thisweek', '/scenarios', '/risks', '/capacity', '/investigation', '/materials', '/data'])
// One chunk per page keeps the first load small (charts and data grid load with the page that uses them).
const OverviewPage = lazy(() => import('./pages/OverviewPage'))
const ScenariosPage = lazy(() => import('./pages/ScenariosPage'))
const ThisWeekPage = lazy(() => import('./pages/ThisWeekPage'))
const RisksPage = lazy(() => import('./pages/RisksPage'))
const MaterialsPage = lazy(() => import('./pages/MaterialsPage'))
const DataPage = lazy(() => import('./pages/DataPage'))
const SettingsPage = lazy(() => import('./pages/SettingsPage'))
const SpecGuardPage = lazy(() => import('./pages/SpecGuardPage'))
const SpecSettingsPage = lazy(() => import('./pages/SpecSettingsPage'))
const GuidePage = lazy(() => import('./pages/GuidePage'))
type Mode = 'light' | 'dark'

/** No plan read or demo POST starts until the browser has received its session cookie and token. */
function SessionGate({ children }: { children: ReactNode }) {
  const { pathname } = useLocation()
  const { t } = useTranslation()
  const protectedRoute = SESSION_ROUTES.has(pathname)
  const session = useQuery({ queryKey: ['session-bootstrap'], queryFn: ensureSession, enabled: protectedRoute,
    staleTime: Infinity, retry: retryTransientGet, retryDelay: (attempt) => Math.min(500 * 2 ** attempt, 1500) })
  if (!protectedRoute) return <>{children}</>
  if (session.isPending) return <LinearProgress role="status" aria-label={t('web.loading')} />
  if (session.isError) return <Alert severity="error" action={<Button color="inherit" onClick={() => void session.refetch()}>{t('web.workspace.retry')}</Button>}>
    {t('web.footer.offline')}
  </Alert>
  return <>{children}</>
}

function LegacyRiskRoute({ plan }: { plan: import('./api/plan').PlanSummary }) {
  const { search } = useLocation()
  const params = new URLSearchParams(search)
  const tab = params.get('tab')
  const destination = tab === 'plant' || (!tab && params.has('line')) ? '/capacity'
    : tab === 'rca' || (!tab && params.has('week')) ? '/investigation'
      : tab === 'scenario' ? '/scenarios' : null
  if (destination) {
    params.delete('tab')
    if (destination === '/scenarios') params.set('view', 'risk')
    return <Navigate replace to={`${destination}?${params}`} />
  }
  return <RisksPage plan={plan} mode="product" />
}

function initialMode(): Mode {
  const stored = localStorage.getItem(MODE_KEY)
  if (stored === 'light' || stored === 'dark') return stored
  return 'dark'
}

export function AppRoutes({ mode = 'dark', onToggleMode = () => undefined }: { mode?: Mode; onToggleMode?: () => void } = {}) {
  return (
    <Suspense fallback={<LinearProgress aria-label="loading" />}>
    <Routes>
      <Route path="/" element={<PortalPage />} />
      <Route path="/overview" element={<PlanGate>{(plan) => <OverviewPage plan={plan} />}</PlanGate>} />
      <Route path="/thisweek" element={<PlanGate>{(plan) => <ThisWeekPage plan={plan} />}</PlanGate>} />
      <Route path="/scenarios" element={<PlanGate>{(plan) => <ScenariosPage plan={plan} />}</PlanGate>} />
      <Route path="/risks" element={<PlanGate>{(plan) => <LegacyRiskRoute plan={plan} />}</PlanGate>} />
      <Route path="/capacity" element={<PlanGate>{(plan) => <RisksPage plan={plan} mode="capacity" />}</PlanGate>} />
      <Route path="/investigation" element={<PlanGate>{(plan) => <RisksPage plan={plan} mode="investigation" />}</PlanGate>} />
      <Route path="/materials" element={<PlanGate>{(plan) => <MaterialsPage plan={plan} />}</PlanGate>} />
      {/* The Data page works without a plan: it loads demos and runs uploaded data itself. */}
      <Route path="/data" element={<DataPage />} />
      <Route path="/settings" element={<SettingsPage mode={mode} onToggleMode={onToggleMode} />} />
      <Route path="/specguard" element={<SpecGuardPage method="rules" />} />
      <Route path="/specguard/ai" element={<SpecGuardPage method="ai" />} />
      <Route path="/specguard/settings" element={<SpecSettingsPage />} />
      <Route path="/guide" element={<GuidePage />} />
      {PAGES.filter((p) => !BUILT.has(p.id)).map((page) => <Route key={page.id} path={`/${page.id}`} element={<PageView page={page} />} />)}
      <Route path="*" element={<NotFound />} />
    </Routes>
    </Suspense>
  )
}

export default function App({ queryClient }: { queryClient?: QueryClient }) {
  const [mode, setMode] = useState<Mode>(initialMode)
  const theme = useMemo(() => buildTheme(mode), [mode])
  const client = useMemo(() => queryClient ?? new QueryClient(), [queryClient])

  const toggle = () => setMode((m) => {
    const next = m === 'dark' ? 'light' : 'dark'
    localStorage.setItem(MODE_KEY, next)
    return next
  })

  return (
    <QueryClientProvider client={client}>
      <ThemeProvider theme={theme}>
        <CssBaseline />
        <BrowserRouter>
          <SessionGate><AppShell mode={mode} onToggleMode={toggle}><AppRoutes mode={mode} onToggleMode={toggle} /></AppShell></SessionGate>
        </BrowserRouter>
      </ThemeProvider>
    </QueryClientProvider>
  )
}
