import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlined'
import ArrowForwardRoundedIcon from '@mui/icons-material/ArrowForwardRounded'
import UploadFileOutlinedIcon from '@mui/icons-material/UploadFileOutlined'
import {
  Alert, Box, Button, Checkbox, Dialog, DialogActions, DialogContent, DialogContentText, FormControlLabel, LinearProgress, List, ListItemButton,
  ListItemText, Paper, Stack, TextField, Typography,
} from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { openSession, spec, SpecError, type SpecCase, type SpecConfig } from '../../api/specguard'
import ConfirmMaterial from './ConfirmMaterial'
import { useSpecText, type SpecText } from './format'
import Results from './Results'

const LIST = ['sg', 'cases'], detail = (id: string) => ['sg', 'case', id]
const code = (e: unknown) => (e instanceof SpecError ? e.code : 'else')

function UploadForm({ config, text, idleHours, busy, error, onUpload }: {
  config: SpecConfig; text: SpecText; idleHours: number; busy: boolean; error: string | null; onUpload: (file: File) => void
}) {
  const { t } = text
  const [file, setFile] = useState<File | null>(null)
  const [safe, setSafe] = useState(false)
  const tooLarge = Boolean(file && file.size > config.max_mb * 1024 * 1024)
  return <Paper component="form" aria-label={t('sg.upload')} sx={{ p: 1.5 }} onSubmit={(e) => { e.preventDefault(); if (file && safe && !tooLarge) onUpload(file) }}>
    <Typography variant="h4" sx={{ mb: 1 }}>{t('sg.upload')}</Typography>
    <Stack spacing={1.5}>
      <Button component="label" variant="outlined" color="inherit" size="small" startIcon={<UploadFileOutlinedIcon />} sx={{ overflowWrap: 'anywhere' }}>
        {file?.name ?? t('sg.file')}
        <Box component="input" type="file" accept=".pdf,.docx,.xlsx,.csv" aria-label={t('sg.file')} onChange={(e: React.ChangeEvent<HTMLInputElement>) => setFile(e.target.files?.[0] ?? null)}
          sx={{ position: 'absolute', width: 1, height: '100%', inset: 0, opacity: 0, cursor: 'pointer' }} />
      </Button>
      <Typography variant="caption" color="textSecondary">{t('sg.uploadHint', { mb: config.max_mb, pages: config.max_pages })}</Typography>
      {file && <Typography variant="caption" color="textSecondary">{t('sg.keep', { hours: idleHours })}</Typography>}
      <FormControlLabel sx={{ alignItems: 'flex-start', m: 0 }} control={<Checkbox size="small" checked={safe} onChange={(e) => setSafe(e.target.checked)} sx={{ p: 0, pr: 1 }} />}
        label={<Typography variant="body2">{t('sg.safe')}</Typography>} />
      <Button type="submit" variant="contained" size="small" disabled={!file || !safe || busy || tooLarge}>{busy ? t('sg.busy') : t('sg.go')}</Button>
      {(tooLarge || error) && <Typography role="alert" variant="body2" color="warning">{text.error(tooLarge ? 'file_too_large' : error!)}</Typography>}
    </Stack>
  </Paper>
}

function SampleChoices({ config, text, busy, prominent, onChoose }: {
  config: SpecConfig; text: SpecText; busy: boolean; prominent: boolean; onChoose: (id: string) => void
}) {
  const { t } = text
  return <Box>
    <Typography variant={prominent ? 'h3' : 'h4'} component="h2">{t('sg.samples')}</Typography>
    <Typography variant="body2" color="textSecondary">{t('sg.samplesHint')}</Typography>
    <List dense disablePadding sx={{ mt: 1, display: 'grid', gridTemplateColumns: prominent ? { xs: '1fr', sm: 'repeat(2, minmax(0, 1fr))' } : '1fr', gap: prominent ? 1 : 0.5 }}>
      {config.samples.map((s) => <ListItemButton key={s.id} disabled={busy} onClick={() => onChoose(s.id)}
        sx={{ borderRadius: 1, px: prominent ? 1.5 : 1, border: 1, borderColor: 'divider', bgcolor: 'background.paper', '&:hover': { borderColor: 'primary.main' } }}>
        <ListItemText primary={text.family(s.family, config.families[s.family]?.label ?? s.family)} secondary={`${t(`sg.g.${s.genre}`)} · ${s.file.split('.').pop()!.toUpperCase()}`} />
        <ArrowForwardRoundedIcon sx={{ ml: 1, fontSize: 18, color: 'primary.main' }} aria-hidden />
      </ListItemButton>)}
    </List>
  </Box>
}

/** The rules version: sample or upload, confirm the material, results with sources, review, close. */
export default function RulesWorkspace() {
  const text = useSpecText()
  const { t } = text
  const client = useQueryClient()
  const [actor, setActor] = useState<string | null>(null)
  const [openId, setOpenId] = useState<string | null>(null)
  const [rematerial, setRematerial] = useState(false)
  const [ask, setAsk] = useState<'clear' | 'rematerial' | null>(null)
  const [expired, setExpired] = useState(false)
  const who = (actor ?? '').trim() || t('sg.visitor')

  const session = useQuery({ queryKey: ['sg', 'session'], queryFn: openSession, staleTime: Infinity, gcTime: 0, retry: 1 })
  const ready = session.isSuccess
  const config = useQuery({ queryKey: ['sg', 'config'], queryFn: spec.config, enabled: ready, staleTime: Infinity, retry: 1 })
  const list = useQuery({ queryKey: LIST, queryFn: spec.list, enabled: ready, retry: false })
  const current = useQuery({ queryKey: detail(openId ?? ''), queryFn: () => spec.get(openId!), enabled: ready && openId !== null, retry: false,
    staleTime: Infinity }) // only this visitor changes it, and every change returns the new state

  const run = useMutation({
    mutationFn: (job: { kind: 'add' | 'material' | 'review' | 'sign'; call: () => Promise<SpecCase> }) => job.call(),
    onSuccess: (c) => {
      client.setQueryData(detail(c.case_id), c)
      setOpenId(c.case_id); setRematerial(false); setExpired(false)
      void client.invalidateQueries({ queryKey: LIST })
    },
    onError: (e) => {
      if (code(e) === 'state_changed' && openId) void client.invalidateQueries({ queryKey: detail(openId) })
    },
  })
  /** A new, empty workspace; used when the old one expired or was cleared. */
  const restart = async (lostDocuments: boolean) => {
    await session.refetch()
    setOpenId(null); setRematerial(false); setExpired(lostDocuments)
    run.reset()
    client.removeQueries({ queryKey: ['sg', 'case'] })
    client.setQueryData(LIST, [])
    await client.invalidateQueries({ queryKey: LIST })
  }
  const clear = useMutation({ mutationFn: spec.clear, onSettled: () => restart(false) })
  // The service deleted the workspace (idle too long or restarted): open a new one and say so.
  const lost = [run.error, list.error, current.error].some((e) => e && code(e) === 'session_required')
  useEffect(() => {
    // oxlint-disable-next-line react/set-state-in-effect -- the reset follows an answer of the service
    if (lost) void restart(true)
    // eslint-disable-next-line react-hooks/exhaustive-deps -- runs once per lost workspace
  }, [lost])

  const failure = (kind: string) => (run.isError && run.variables.kind === kind ? code(run.error) : null)
  const show = (id: string) => { run.reset(); setRematerial(false); setExpired(false); setOpenId(id) }

  if (session.isError || config.isError) return <Alert severity="error" action={<Button color="inherit" onClick={() => { void session.refetch(); void config.refetch() }}>{t('sg.retry')}</Button>}>
    {text.error(code(session.error ?? config.error) === 'busy' ? 'busy' : 'network')}</Alert>
  if (!session.data || !config.data) return <LinearProgress role="status" aria-label={t('sg.loading')} />

  const c = current.data, conf = config.data
  const confirming = c && (!c.choice || rematerial)
  return <>
    <Typography color="textSecondary" sx={{ mb: 1.5, maxWidth: 900 }}>{t('sg.rules.intro')}</Typography>
    <Alert severity="info" variant="outlined" sx={{ mb: 2.5 }}>{t('sg.notice')}</Alert>
    {expired && <Alert severity="warning" sx={{ mb: 2.5 }}>{t('sg.expired')}</Alert>}
    <Box sx={{ display: 'grid', gridTemplateColumns: { xs: 'minmax(0,1fr)', md: '270px minmax(0,1fr)' }, gap: 3, alignItems: 'start' }}>
      <Stack spacing={2.5} component="aside" sx={{ order: { xs: c ? 1 : 2, md: 1 } }}>
        {c && <SampleChoices config={conf} text={text} busy={run.isPending} prominent={false}
          onChoose={(id) => run.mutate({ kind: 'add', call: () => spec.sample(id, who) })} />}
        <UploadForm key={list.data?.length ?? 0} config={conf} text={text} idleHours={session.data.idle_hours} busy={run.isPending && run.variables.kind === 'add'} error={failure('add')}
          onUpload={(file) => run.mutate({ kind: 'add', call: () => spec.upload(file, who) })} />
        <Box>
          <Typography variant="h4" component="h2">{t('sg.docs')}</Typography>
          {!list.data?.length ? <Typography variant="body2" color="textSecondary">{t('sg.noDocs')}</Typography> : <>
            <List dense disablePadding>{list.data.map((d) => <ListItemButton key={d.case_id} selected={d.case_id === openId} onClick={() => show(d.case_id)} sx={{ borderRadius: 1, px: 1 }}>
              <ListItemText primary={d.file} secondary={t(`sg.stt.${d.status}`)} slotProps={{ primary: { sx: { overflowWrap: 'anywhere' } } }} />
            </ListItemButton>)}</List>
            <Button size="small" color="inherit" startIcon={<DeleteOutlineIcon />} onClick={() => setAsk('clear')}>{t('sg.clear')}</Button>
          </>}
        </Box>
        <TextField size="small" label={t('sg.reviewer')} value={actor ?? t('sg.visitor')} onChange={(e) => setActor(e.target.value)} slotProps={{ htmlInput: { maxLength: 40 } }} />
      </Stack>
      <Box sx={{ minWidth: 0, order: { xs: c ? 2 : 1, md: 2 } }}>
        {current.isError ? <Alert severity="warning">{text.error(code(current.error))}</Alert>
          : openId && !c ? <LinearProgress role="status" aria-label={t('sg.loading')} />
            : !c ? <Paper sx={{ p: { xs: 2, sm: 3 } }}><SampleChoices config={conf} text={text} busy={run.isPending} prominent
              onChoose={(id) => run.mutate({ kind: 'add', call: () => spec.sample(id, who) })} /></Paper> : <>
              <Typography variant="h2" sx={{ overflowWrap: 'anywhere' }}>{c.file}</Typography>
              <Typography color="textSecondary" variant="body2" sx={{ mb: 2 }}>{[c.choice && t(`sg.g.${c.choice.genre}`), c.choice && `${t('sg.product')} ${c.choice.product}`,
                c.choice?.lot && `${t('sg.lot')} ${c.choice.lot}`, c.pages > 0 && t('sg.pages', { n: c.pages })].filter(Boolean).join(t('sg.sep'))}</Typography>
              <Typography variant="caption" color="primary.main" sx={{ display: 'block', mb: 1.5 }}>{t(confirming ? 'sg.stage.material' : 'sg.stage.results')}</Typography>
              {failure('material') === 'state_changed' || failure('review') === 'state_changed' ? <Alert severity="warning" sx={{ mb: 2 }}>{text.error('state_changed')}</Alert> : null}
              {confirming ? <ConfirmMaterial key={c.case_id} c={c} config={conf} text={text} busy={run.isPending} error={failure('material')}
                onConfirm={(choice) => run.mutate({ kind: 'material', call: () => spec.material(c, who, choice) })} />
                : <Results key={c.case_id} c={c} config={conf} text={text} busy={run.isPending} error={failure('review') ?? failure('sign')}
                  onReview={(input) => run.mutate({ kind: 'review', call: () => spec.review(c, who, input) })}
                  onSignOff={() => run.mutate({ kind: 'sign', call: () => spec.signOff(c, who) })}
                  onRematerial={() => (Object.keys(c.reviews).length ? setAsk('rematerial') : setRematerial(true))} />}
            </>}
      </Box>
    </Box>
    <Dialog open={ask !== null} onClose={() => setAsk(null)}>
      <DialogContent><DialogContentText>{t(ask === 'clear' ? 'sg.clearAsk' : 'sg.rematerial')}</DialogContentText></DialogContent>
      <DialogActions>
        <Button color="inherit" onClick={() => setAsk(null)}>{t('sg.cancel')}</Button>
        <Button onClick={() => { if (ask === 'clear') clear.mutate(); else setRematerial(true); setAsk(null) }}>{t(ask === 'clear' ? 'sg.clear' : 'sg.otherMaterial')}</Button>
      </DialogActions>
    </Dialog>
  </>
}
