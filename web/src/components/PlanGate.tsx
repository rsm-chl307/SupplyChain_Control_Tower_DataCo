import { Alert, Box, Button, CircularProgress, Stack, Typography } from '@mui/material'
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { ApiError } from '../api/client'
import { usePlanJob, usePlanSummary, type PlanSummary } from '../api/plan'

const AUTOLOADED = 'ct.demoAutoloaded'
const PENDING_MS = 120_000 // matches waitForJob's bounded polling window
type Attempt = 'idle' | 'pending' | 'failed'

function savedAttempt(): Attempt {
  const value = sessionStorage.getItem(AUTOLOADED)
  if (!value) return 'idle'
  if (value.startsWith('pending:')) {
    const until = Number(value.slice('pending:'.length))
    if (Number.isFinite(until) && until > Date.now()) return 'pending'
  }
  return 'failed' // includes the older "1" marker; never start a second job blindly
}

function demoError(error: Error | null, t: (key: string) => string): string {
  if (error instanceof ApiError) {
    if (error.code === 'ORIGIN_NOT_ALLOWED') return t('web.plan.demo_origin')
    if (error.code === 'CSRF_FAILED' || error.code === 'SESSION_REQUIRED') return t('web.plan.demo_session')
  }
  return t('web.plan.failed')
}

/** Auto-load once per session, then follow the published plan without repeating a POST after refresh. */
export default function PlanGate({ children }: { children: (plan: PlanSummary) => ReactNode }) {
  const { t } = useTranslation()
  const [attempt, setAttempt] = useState<Attempt>(savedAttempt)
  const summary = usePlanSummary(attempt === 'pending')
  const job = usePlanJob()
  const started = useRef(false)
  const jobActive = useRef(false)
  const [checking, setChecking] = useState(false)
  const checkingRef = useRef(false)

  const mark = useCallback((next: Attempt) => {
    setAttempt(next)
    if (next === 'idle') sessionStorage.removeItem(AUTOLOADED)
    else sessionStorage.setItem(AUTOLOADED, next === 'pending' ? `pending:${Date.now() + PENDING_MS}` : 'failed')
  }, [])
  const startJob = useCallback(() => {
    if (jobActive.current) return
    jobActive.current = true
    mark('pending')
    job.mutate({ kind: 'demo' }, {
      onError: () => mark('failed'),
      onSettled: () => { jobActive.current = false },
    })
  }, [job, mark])

  useEffect(() => {
    if (summary.data?.loaded) {
      sessionStorage.removeItem(AUTOLOADED)
    } else if (summary.data && !summary.data.loaded && attempt === 'idle' && !started.current) {
      started.current = true
      startJob()
    }
  }, [summary.data, attempt, startJob])

  useEffect(() => {
    if (attempt !== 'pending') return
    const value = sessionStorage.getItem(AUTOLOADED)
    const until = value?.startsWith('pending:') ? Number(value.slice('pending:'.length)) : Date.now()
    const timer = window.setTimeout(() => mark('failed'), Math.max(0, until - Date.now()))
    return () => window.clearTimeout(timer)
  }, [attempt, mark])

  const retry = async () => {
    if (checkingRef.current || jobActive.current) return
    checkingRef.current = true
    setChecking(true)
    try {
      // A previous request may have completed after a refresh. Re-read before any new POST.
      const fresh = await summary.refetch()
      if (fresh.data?.loaded || fresh.isError) return
      startJob()
    } finally {
      checkingRef.current = false
      setChecking(false)
    }
  }

  if (summary.isError && !summary.data?.loaded) return <Alert severity="error" action={<Button color="inherit" size="small" onClick={() => void summary.refetch()}>{t('web.workspace.retry')}</Button>}>
    {t('web.workspace.plan_unavailable')}
  </Alert>
  if (summary.data?.loaded) return <>{children(summary.data)}</>
  if (job.isPending || summary.isLoading || attempt === 'pending' || checking) {
    return <Stack direction="row" spacing={2} sx={{ alignItems: 'center', py: 6 }} role="status">
      <CircularProgress size={22} />
      <Typography>{t('shell.demo.autoloading')}</Typography>
    </Stack>
  }
  return <Box sx={{ py: 3 }}>
    {(job.isError || attempt === 'failed') && <Alert severity="error" sx={{ mb: 2 }}>
      {job.isError ? demoError(job.error, t) : t('web.plan.demo_incomplete')}
    </Alert>}
    <Typography variant="h3" sx={{ mb: 1 }}>{t('shell.empty.subtitle')}</Typography>
    <Typography color="text.secondary" sx={{ mb: 2 }}>{t('shell.empty.body')}</Typography>
    <Stack direction="row" spacing={1} sx={{ flexWrap: 'wrap', rowGap: 1 }}>
      <Button variant="contained" disabled={checking || job.isPending} onClick={() => void retry()}>
        {attempt === 'failed' ? t('web.workspace.retry') : t('shell.empty.load_extended')}
      </Button>
      <Button component={Link} to="/data">{t('web.workspace.open_data')}</Button>
    </Stack>
  </Box>
}
