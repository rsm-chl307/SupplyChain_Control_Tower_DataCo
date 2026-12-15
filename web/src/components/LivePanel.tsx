import RefreshIcon from '@mui/icons-material/Refresh'
import InfoOutlinedIcon from '@mui/icons-material/InfoOutlined'
import { Alert, Button, Grid, InputAdornment, Paper, Snackbar, TextField, Tooltip, Typography } from '@mui/material'
import { useState } from 'react'
import { usePlanJob, type LiveSettings } from '../api/plan'
import { useLabels } from '../lib/labels'

const FIELDS = [
  { key: 'demand_pct', label: 'live.demand_pct', help: 'live.demand_help', min: -50, max: 100 },
  { key: 'capacity_pct', label: 'live.capacity_pct', help: 'live.capacity_help', min: -100, max: 0 },
  { key: 'lost_pct', label: 'live.lost_pct', help: 'planning.help.lost_sales_pct', min: 0, max: 100 },
] as const

/** Give it key={JSON.stringify(settings)} so it resets after a recalculation.
 * Live adjustment (Streamlit enterprise_views.render_live_panel): recalculate the four scenarios. */
export default function LivePanel({ settings }: { settings: LiveSettings }) {
  const { t } = useLabels()
  const job = usePlanJob()
  const [values, setValues] = useState<LiveSettings>(settings)
  const [done, setDone] = useState(false)
  const invalid = FIELDS.some((f) => !(values[f.key] >= f.min && values[f.key] <= f.max))

  return (
    <Paper sx={{ p: 2, mb: 2 }}>
      <Grid sx={{ alignItems: 'flex-end' }} container spacing={2}>
        <Grid size={{ xs: 12, md: 3 }}>
          <Typography variant="h4" component="h2">{t('live.title')}</Typography>
          <Typography variant="body2" color="text.secondary">{t('live.caption')}</Typography>
        </Grid>
        {FIELDS.map((f) => (
          <Grid key={f.key} size={{ xs: 12, sm: 4, md: 2 }}>
            <TextField
              label={t(f.label)} type="number" size="small" fullWidth value={values[f.key]}
              slotProps={{
                htmlInput: { min: f.min, max: f.max, step: 5 },
                input: { endAdornment: (
                  <InputAdornment position="end">
                    <Tooltip title={t(f.help)}><InfoOutlinedIcon fontSize="small" color="action" aria-label={t(f.help)} /></Tooltip>
                  </InputAdornment>) },
              }}
              onChange={(e) => setValues({ ...values, [f.key]: Number(e.target.value) })}
              error={!(values[f.key] >= f.min && values[f.key] <= f.max)}
            />
          </Grid>
        ))}
        <Grid size={{ xs: 12, md: 3 }}>
          <Button fullWidth variant="contained" startIcon={<RefreshIcon />} disabled={invalid || job.isPending}
            onClick={() => job.mutate({ kind: 'recalculate', settings: values }, { onSuccess: () => setDone(true) })}>
            {job.isPending ? t('live.running') : t('live.recalculate')}
          </Button>
        </Grid>
      </Grid>
      {job.isError && <Alert severity="error" sx={{ mt: 2 }}>{t('web.plan.failed')}</Alert>}
      <Snackbar open={done} autoHideDuration={4000} onClose={() => setDone(false)} message={t('live.done')} />
    </Paper>
  )
}
