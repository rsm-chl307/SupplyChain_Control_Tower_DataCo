import { CssBaseline, ThemeProvider } from '@mui/material'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { useEffect, useMemo, useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { ensureSession } from './api/client'
import AppShell from './components/AppShell'
import NotFound from './pages/NotFound'
import PageView from './pages/PageView'
import { PAGES } from './pages/pages'
import { buildTheme } from './theme'

const MODE_KEY = 'ct.mode'
type Mode = 'light' | 'dark'

function initialMode(): Mode {
  const stored = localStorage.getItem(MODE_KEY)
  if (stored === 'light' || stored === 'dark') return stored
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/overview" replace />} />
      {PAGES.map((page) => <Route key={page.id} path={`/${page.id}`} element={<PageView page={page} />} />)}
      <Route path="*" element={<NotFound />} />
    </Routes>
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
