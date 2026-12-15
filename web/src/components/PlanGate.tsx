import { Alert, Box, Button, CircularProgress, Stack, Typography } from '@mui/material'
import { useEffect, useRef, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { usePlanJob, usePlanSummary, type PlanSummary } from '../api/plan'

const AUTOLOADED = 'ct.demoAutoloaded'

/** Loads the extended demo once per browser session (as the Streamlit app does), then renders the page. */
export default function PlanGate({ children }: { children: (plan: PlanSummary) => ReactNode }) {
  const { t } = useTranslation()
  const summary = usePlanSummary()
  const job = usePlanJob()
  const started = useRef(false)

  useEffect(() => {
    if (summary.data && !summary.data.loaded && !started.current && !sessionStorage.getItem(AUTOLOADED)) {
      started.current = true
      sessionStorage.setItem(AUTOLOADED, '1')
      job.mutate({ kind: 'demo' })
    }
  }, [summary.data, job])

  if (summary.isError) return <Alert severity="error">{t('web.footer.offline')}</Alert>
  if (summary.data?.loaded) return <>{children(summary.data)}</>
  if (job.isPending || summary.isLoading) {
    return (
      <Stack direction="row" spacing={2} sx={{ alignItems: 'center', py: 6 }} role="status">
        <CircularProgress size={22} />
        <Typography>{t('shell.demo.autoloading')}</Typography>
      </Stack>
    )
  }
  return (
    <Box sx={{ py: 3 }}>
      {job.isError && <Alert severity="error" sx={{ mb: 2 }}>{t('web.plan.failed')}</Alert>}
      <Typography variant="h3" sx={{ mb: 1 }}>{t('shell.empty.subtitle')}</Typography>
      <Typography color="text.secondary" sx={{ mb: 2 }}>{t('shell.empty.body')}</Typography>
      <Button variant="contained" onClick={() => job.mutate({ kind: 'demo' })}>{t('shell.empty.load_extended')}</Button>
    </Box>
  )
}
