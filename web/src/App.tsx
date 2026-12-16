import { CssBaseline, LinearProgress, ThemeProvider } from '@mui/material'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { lazy, Suspense, useEffect, useMemo, useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { ensureSession } from './api/client'
import AppShell from './components/AppShell'
import PlanGate from './components/PlanGate'
import NotFound from './pages/NotFound'
import PageView from './pages/PageView'
import { PAGES } from './pages/pages'
import { buildTheme } from './theme'

const MODE_KEY = 'ct.mode'
const BUILT = new Set(['overview', 'thisweek', 'scenarios', 'risks', 'materials', 'data'])
// One chunk per page keeps the first load small (charts and data grid load with the page that uses them).
const OverviewPage = lazy(() => import('./pages/OverviewPage'))
const ScenariosPage = lazy(() => import('./pages/ScenariosPage'))
const ThisWeekPage = lazy(() => import('./pages/ThisWeekPage'))
const RisksPage = lazy(() => import('./pages/RisksPage'))
const MaterialsPage = lazy(() => import('./pages/MaterialsPage'))
const DataPage = lazy(() => import('./pages/DataPage'))
type Mode = 'light' | 'dark'

function initialMode(): Mode {
  const stored = localStorage.getItem(MODE_KEY)
  if (stored === 'light' || stored === 'dark') return stored
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

export function AppRoutes() {
  return (
    <Suspense fallback={<LinearProgress aria-label="loading" />}>
    <Routes>
      <Route path="/" element={<Navigate to="/overview" replace />} />
      <Route path="/overview" element={<PlanGate>{(plan) => <OverviewPage plan={plan} />}</PlanGate>} />
      <Route path="/thisweek" element={<PlanGate>{(plan) => <ThisWeekPage plan={plan} />}</PlanGate>} />
      <Route path="/scenarios" element={<PlanGate>{(plan) => <ScenariosPage plan={plan} />}</PlanGate>} />
      <Route path="/risks" element={<PlanGate>{(plan) => <RisksPage plan={plan} />}</PlanGate>} />
      <Route path="/materials" element={<PlanGate>{(plan) => <MaterialsPage plan={plan} />}</PlanGate>} />
      {/* The Data page works without a plan: it loads demos and runs uploaded data itself. */}
      <Route path="/data" element={<DataPage />} />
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

  useEffect(() => { void ensureSession().catch(() => undefined) }, [])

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
          <AppShell mode={mode} onToggleMode={toggle}><AppRoutes /></AppShell>
        </BrowserRouter>
      </ThemeProvider>
    </QueryClientProvider>
  )
}
