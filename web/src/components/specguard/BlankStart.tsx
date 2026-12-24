import AddRoundedIcon from '@mui/icons-material/AddRounded'
import { Alert, Button, Paper, Stack, Typography } from '@mui/material'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { spec, SpecError } from '../../api/specguard'
import { useSpecText } from './format'

/** Nothing is set up yet: load the example materials or add an own one. */
export default function BlankStart({ onAdd }: { onAdd?: () => void }) {
  const text = useSpecText()
  const { t } = text
  const client = useQueryClient()
  const load = useMutation({ mutationFn: spec.examples, onSuccess: () => Promise.all([['sg', 'admin'], ['sg', 'config']].map((queryKey) => client.invalidateQueries({ queryKey }))) })
  const add = { variant: 'outlined', startIcon: <AddRoundedIcon /> } as const
  return <Paper sx={{ p: { xs: 2, sm: 3 } }} component="section" aria-label={t('sg.blank.title')}>
    <Typography variant="h3" component="h2">{t('sg.blank.title')}</Typography>
    <Typography sx={{ my: 1.5, maxWidth: 720 }}>{t('sg.blank.p')}</Typography>
    <Stack direction={{ xs: 'column', sm: 'row' }} sx={{ gap: 1.5 }}>
      <Button variant="contained" disabled={load.isPending} onClick={() => load.mutate()}>{t(load.isPending ? 'sg.busy' : 'sg.blank.load')}</Button>
      {onAdd ? <Button {...add} onClick={onAdd}>{t('sg.new.add')}</Button> : <Button {...add} component={Link} to="/specguard/settings?new=1">{t('sg.new.add')}</Button>}
    </Stack>
    {load.error && <Alert severity="warning" role="alert" sx={{ mt: 2 }}>{text.error(load.error instanceof SpecError ? load.error.code : 'else')}</Alert>}
  </Paper>
}
