import PlayArrowIcon from '@mui/icons-material/PlayArrow'
import UploadFileIcon from '@mui/icons-material/UploadFile'
import { Alert, Button, CircularProgress, Paper, Stack, Typography } from '@mui/material'
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { ApiError } from '../api/client'
import { usePlanJob, usePlanSummary, type PlanSummary } from '../api/plan'

const DEMO_LOAD = 'ct.demoAutoloaded' // the name is older than the button; open browser tabs still hold it
const PENDING_MS = 120_000 // matches waitForJob's bounded polling window
type Attempt = 'idle' | 'pending' | 'failed'

function savedAttempt(): Attempt {
  const value = sessionStorage.getItem(DEMO_LOAD)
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

/** Without a plan the visitor chooses: load the demo or import own data. Nothing is loaded unasked.
    A demo that was started is followed after a refresh without a second POST. */
export default function PlanGate({ children }: { children: (plan: PlanSummary) => ReactNode }) {
  const { t } = useTranslation()
  const [attempt, setAttempt] = useState<Attempt>(savedAttempt)
  const summary = usePlanSummary(attempt === 'pending')
  const job = usePlanJob()
  const jobActive = useRef(false)
  const [checking, setChecking] = useState(false)
  const checkingRef = useRef(false)

  const mark = useCallback((next: Attempt) => {
    setAttempt(next)
    if (next === 'idle') sessionStorage.removeItem(DEMO_LOAD)
    else sessionStorage.setItem(DEMO_LOAD, next === 'pending' ? `pending:${Date.now() + PENDING_MS}` : 'failed')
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
    if (summary.data?.loaded) sessionStorage.removeItem(DEMO_LOAD)
  }, [summary.data])

  useEffect(() => {
    if (attempt !== 'pending') return
    const value = sessionStorage.getItem(DEMO_LOAD)
    const until = value?.startsWith('pending:') ? Number(value.slice('pending:'.length)) : Date.now()
    const timer = window.setTimeout(() => mark('failed'), Math.max(0, until - Date.now()))
    return () => window.clearTimeout(timer)
  }, [attempt, mark])

  const loadDemo = async () => {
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
  const loadingDemo = job.isPending || attempt === 'pending' || checking
  if (loadingDemo || summary.isLoading) {
    return <Stack direction="row" spacing={2} sx={{ alignItems: 'center', py: 6 }} role="status">
      <CircularProgress size={22} />
      <Typography>{t(loadingDemo ? 'shell.demo.autoloading' : 'web.loading')}</Typography>
    </Stack>
  }
  return <Paper sx={{ p: { xs: 2.5, sm: 4 }, maxWidth: 760 }} component="section" aria-label={t('shell.empty.subtitle')}>
    {(job.isError || attempt === 'failed') && <Alert severity="error" sx={{ mb: 2 }}>
      {job.isError ? demoError(job.error, t) : t('web.plan.demo_incomplete')}
    </Alert>}
    <Typography variant="h3" component="h2" sx={{ mb: 1 }}>{t('shell.empty.subtitle')}</Typography>
    <Typography color="text.secondary" sx={{ mb: 2.5 }}>{t('shell.empty.body')}</Typography>
    <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5}>
      <Button variant="contained" size="large" startIcon={<PlayArrowIcon />} onClick={() => void loadDemo()}>
        {t(attempt === 'failed' ? 'web.workspace.retry' : 'web.plan.load_demo')}
      </Button>
      <Button variant="outlined" size="large" startIcon={<UploadFileIcon />} component={Link} to="/data?source=upload">{t('web.plan.import_data')}</Button>
    </Stack>
  </Paper>
}
