import AddRoundedIcon from '@mui/icons-material/AddRounded'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlined'
import ArrowForwardRoundedIcon from '@mui/icons-material/ArrowForwardRounded'
import {
  Accordion, AccordionDetails, AccordionSummary, Alert, Box, Button, Dialog, DialogActions, DialogContent, DialogContentText, LinearProgress, List, ListItemButton,
  ListItemText, Paper, Stack, TextField, Typography,
} from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { openSession, spec, SpecError, type AiPlan, type SpecCase } from '../../api/specguard'
import { useGoUp } from '../../lib/navigation'
import BlankStart from './BlankStart'
import AiAccess from './AiAccess'
import AiRun from './AiRun'
import AiSuggestion from './AiSuggestion'
import ConfirmMaterial from './ConfirmMaterial'
import Demos from './Demos'
import { useSpecText, type SpecText } from './format'
import Results from './Results'
import UploadForm from './UploadForm'

const LIST = ['sg', 'cases'], detail = (id: string) => ['sg', 'case', id], AI = ['sg', 'ai'], aiPlan = (id: string) => ['sg', 'aiPlan', id]
const code = (e: unknown) => (e instanceof SpecError ? e.code : 'else')

/** How the AI version works and what leaves the service. */
function AiExplained({ text: { t, known }, design = 'text' }: { text: SpecText; design?: string }) {
  const step = (key: string) => known(`${key}.${design}`, t(key))
  return <Accordion sx={{ mt: 2.5 }}>
    <AccordionSummary expandIcon={<ArrowForwardRoundedIcon sx={{ transform: 'rotate(90deg)' }} />}>{t('sg.ai.details')}</AccordionSummary>
    <AccordionDetails><Typography variant="h4">{t('sg.ai.flow')}</Typography><Box component="ol" sx={{ m: 0, pl: 2.5 }}>
      {[1, 2, 3, 4].map((n) => <Typography component="li" variant="body2" key={n} sx={{ mb: 0.5 }}><b>{step(`sg.ai.step${n}`)}</b>{t('sg.colon')}{step(`sg.ai.step${n}d`)}</Typography>)}
    </Box>
    <Typography variant="h4" sx={{ mt: 2 }}>{t('sg.ai.sentTitle')}</Typography>
      <Typography variant="body2">{t('sg.ai.sent')}</Typography>
      <Typography variant="body2" color="textSecondary" sx={{ mt: 1.5 }}><b>{t('sg.ai.keptTitle')}</b>{t('sg.colon')}{t('sg.ai.kept')}</Typography>
      <Typography variant="body2" color="textSecondary" sx={{ mt: 1.5 }}>{t('sg.ai.retention')}</Typography>
    </AccordionDetails>
  </Accordion>
}

/** Both versions: sample or upload, confirm the material, results with sources, review, close. */
export default function Workspace({ method, canAdd = false }: { method: 'rules' | 'ai'; canAdd?: boolean }) {
  const text = useSpecText()
  const { t } = text
  const client = useQueryClient()
  const [actor, setActor] = useState<string | null>(null)
  // The open document is part of the address, so that Back leads from it to the start page.
  const { pathname, search } = useLocation()
  const navigate = useNavigate()
  const { goUp, linkUp } = useGoUp()
  const query = new URLSearchParams(search)
  const openId = query.get('doc')
  const rematerial = query.has('change')
  const address = (id: string) => `${pathname}?doc=${id}`
  const [ask, setAsk] = useState<'clear' | 'rematerial' | null>(null)
  const [expired, setExpired] = useState(false)
  const [file, setFile] = useState<File | null>(null)
  const [pendingFile, setPendingFile] = useState<File | null>(null)
  const [unlockOpen, setUnlockOpen] = useState(false)
  const [pickAgain, setPickAgain] = useState(false)
  const who = (actor ?? '').trim() || t('sg.visitor')

  const session = useQuery({ queryKey: ['sg', 'session'], queryFn: openSession, staleTime: Infinity, gcTime: 0, retry: 1 })
  const ready = session.isSuccess
  const config = useQuery({ queryKey: ['sg', 'config'], queryFn: spec.config, enabled: ready, staleTime: Infinity, retry: 1 })
  const list = useQuery({ queryKey: LIST, queryFn: spec.list, enabled: ready, retry: false })
  const current = useQuery({ queryKey: detail(openId ?? ''), queryFn: () => spec.get(openId!), enabled: ready && openId !== null, retry: false,
    staleTime: Infinity }) // only this visitor changes it, and every change returns the new state

  const run = useMutation({
    mutationFn: (job: { kind: 'add' | 'demo' | 'material' | 'review' | 'sign' | 'accept'; call: () => Promise<SpecCase> }) => job.call(),
    onSuccess: (c, { kind }) => {
      if (kind === 'material') client.removeQueries({ queryKey: aiPlan(c.case_id) }) // old suggestions are void
      if (kind === 'add') setFile(null)
      client.setQueryData(detail(c.case_id), c)
      setExpired(false)
      void client.invalidateQueries({ queryKey: LIST })
    },
    onError: (e) => {
      if (code(e) === 'state_changed' && openId) void client.invalidateQueries({ queryKey: detail(openId) })
    },
  })
  const withAi = method === 'ai'
  const ai = useQuery({ queryKey: AI, queryFn: spec.aiStatus, enabled: ready && withAi, staleTime: 60_000, retry: false })
  const plan = useQuery({ queryKey: aiPlan(openId ?? ''), queryFn: () => spec.aiPlan(openId!), retry: false, staleTime: Infinity,
    enabled: withAi && Boolean(ai.data?.unlocked && current.data?.choice && !current.data.sign_off) })
  const aiRun = useMutation({
    mutationFn: ({ c, consent, again }: { c: SpecCase; consent: boolean; again: boolean }) => spec.aiRun(c, who, consent, again),
    onSuccess: async (result, { c }) => {
      // Values of the rules that the AI did not confirm no longer decide: fetch the document again first.
      if (result.seq && result.seq !== c.seq) await client.invalidateQueries({ queryKey: detail(c.case_id) })
      client.setQueryData<AiPlan>(aiPlan(c.case_id), (old) => old && { ...old, calls: 0, result })
    },
  })
  const access = useMutation({ mutationFn: (password: string | null) => (password === null ? spec.aiLock() : spec.aiUnlock(password)),
    onSuccess: (status) => {
      client.setQueryData(AI, status); client.removeQueries({ queryKey: ['sg', 'aiPlan'] }); aiRun.reset()
      if (status.unlocked) { setUnlockOpen(false); if (pendingFile) { setFile(pendingFile); setPendingFile(null); setPickAgain(false) } }
    } })
  /** A new, empty workspace; used when the old one expired or was cleared. */
  const restart = async (lostDocuments: boolean) => {
    await session.refetch()
    navigate(pathname, { replace: true }); setExpired(lostDocuments); setFile(null)
    run.reset(); aiRun.reset()
    for (const key of ['case', 'ai', 'aiPlan']) client.removeQueries({ queryKey: ['sg', key] })
    client.setQueryData(LIST, [])
    await client.invalidateQueries({ queryKey: LIST })
  }
  const clear = useMutation({ mutationFn: spec.clear, onSettled: () => restart(false) })
  // The service deleted the workspace (idle too long or restarted): open a new one and say so.
  const lost = [run.error, list.error, current.error, ai.error, access.error, plan.error, aiRun.error].some((e) => e && code(e) === 'session_required')
  useEffect(() => {
    // oxlint-disable-next-line react/set-state-in-effect -- the reset follows an answer of the service
    if (lost) void restart(true)
    // eslint-disable-next-line react-hooks/exhaustive-deps -- runs once per lost workspace
  }, [lost])

  const failure = (kind: string) => (run.isError && run.variables.kind === kind ? code(run.error) : null)
  // The password period ended while the page was open.
  const relock = [plan.error, aiRun.error].some((e) => e && code(e) === 'ai_locked')
  useEffect(() => { if (relock) void client.invalidateQueries({ queryKey: AI }) }, [relock, client])
  // Messages belong to the document they were about, also when the person leaves it with Back.
  const resetRun = run.reset, resetAiRun = aiRun.reset
  useEffect(() => { resetRun(); resetAiRun() }, [openId, rematerial, resetRun, resetAiRun])
  // Given with the call, not with the mutation: it is skipped when the person has left the page meanwhile.
  const openWhenReady = { onSuccess: (added: SpecCase) => navigate(address(added.case_id)) }

  if (session.isError || config.isError) return <Alert severity="error" action={<Button color="inherit" onClick={() => { void session.refetch(); void config.refetch() }}>{t('sg.retry')}</Button>}>
    {text.error(code(session.error ?? config.error) === 'busy' ? 'busy' : 'network')}</Alert>
  if (!session.data || !config.data) return <LinearProgress role="status" aria-label={t('sg.loading')} />

  if (withAi && ai.isError) return <Alert severity="error" action={<Button color="inherit" onClick={() => void ai.refetch()}>{t('sg.retry')}</Button>}>{text.error(code(ai.error))}</Alert>
  if (withAi && !ai.data) return <LinearProgress role="status" aria-label={t('sg.loading')} />
  if (withAi && !ai.data!.configured) return <>
    <Alert severity="info" action={<Button component={Link} to="/specguard" color="inherit" size="small">{t('sg.ai.backRules')}</Button>}>{t('sg.ai.off')}</Alert>
    <AiExplained text={text} />
  </>

  const c = current.data, conf = config.data, blank = Object.keys(conf.families).length === 0
  const result = withAi && ai.data?.unlocked && !c?.sign_off ? plan.data?.result : null
  const pending = result && c ? result.items.filter((i) => (i.value || i.readings) && !c.reviews[i.ctq_id]).map((i) => i.ctq_id) : []
  /** A sample with its prepared choice of material, straight to the results. */
  const demo = async (id: string) => {
    if (blank) await spec.examples()
    const added = await spec.sample(id, who)
    const shown = await spec.material(added, who, { ...added.suggested!, product_missing_ok: false, supplier: null })
    if (blank) await Promise.all([['sg', 'config'], ['sg', 'admin']].map((queryKey) => client.invalidateQueries({ queryKey })))
    return shown
  }
  const acceptFile = (next: File | null) => {
    if (withAi && !ai.data?.unlocked && next) { setPendingFile(next); setUnlockOpen(true) }
    else { setFile(next); setPickAgain(false) }
  }
  const showDemos = !openId && (blank || conf.samples.length > 0)
  const confirming = c && (!c.choice || rematerial)
  return <>
    <Typography color="textSecondary" sx={{ mb: 1.5, maxWidth: 900 }}>{t(!withAi ? 'sg.rules.intro' : ai.data!.design === 'fields' ? 'sg.ai.introAll' : 'sg.ai.intro')}</Typography>
    {withAi && <AiAccess ai={ai.data!} text={text} busy={access.isPending} error={access.isError ? code(access.error) : null}
      open={unlockOpen} onOpen={() => setUnlockOpen(true)} onClose={() => { setUnlockOpen(false); setPendingFile(null) }} onUnlock={(p) => access.mutate(p)} onLock={() => access.mutate(null)} />}
    {expired && <Alert severity="warning" sx={{ mb: 2.5 }}>{t('sg.expired')}</Alert>}
    <Box sx={{ display: 'grid', gridTemplateColumns: { xs: 'minmax(0,1fr)', lg: c ? 'minmax(0,1fr) 240px' : 'minmax(0,1fr) 320px' }, gridTemplateRows: { lg: showDemos ? 'auto 1fr' : 'none' }, gap: 3, alignItems: 'start' }}>
      <Box sx={{ minWidth: 0, gridRow: { lg: showDemos ? 'span 2' : 'auto' } }}>
        {current.isError ? <Alert severity="warning" action={<Button component={Link} {...linkUp(pathname)} color="inherit" size="small">{t('sg.set.back')}</Button>}>{text.error(code(current.error))}</Alert>
          : openId && !c ? <LinearProgress role="status" aria-label={t('sg.loading')} />
            : !c && blank ? <BlankStart />
            : !c ? <Stack spacing={2.5}>
              <UploadForm key={list.data?.length ?? 0} config={conf} text={text} idleHours={session.data.idle_hours} file={file} onFile={acceptFile}
                onPick={() => { if (withAi && !ai.data?.unlocked) { setPickAgain(true); setUnlockOpen(true); return false } setPickAgain(false); return true }}
                busy={run.isPending && run.variables.kind === 'add'} error={failure('add')}
                onUpload={(upload) => run.mutate({ kind: 'add', call: () => spec.upload(upload, who) }, openWhenReady)} />
              {canAdd && <Box><Button component={Link} to="/specguard/settings?new=1" size="small" startIcon={<AddRoundedIcon />}>{t('sg.new.entry')}</Button></Box>}
              {withAi && pickAgain && ai.data?.unlocked && !file && <Alert severity="info">{t('sg.ai.pickAgain')}</Alert>}
              {withAi && <AiExplained text={text} design={ai.data!.design} />}
            </Stack> : <>
              <Button component={Link} {...linkUp(pathname)} variant="outlined" color="inherit" sx={{ mb: 2 }}>{t('sg.anotherDocument')}</Button>
              <Typography variant="h2" sx={{ overflowWrap: 'anywhere' }}>{c.file}</Typography>
              <Typography color="textSecondary" variant="body2" sx={{ mb: 2 }}>{[c.choice && t(`sg.g.${c.choice.genre}`), c.choice && `${t('sg.product')} ${c.choice.product}`,
                c.choice?.lot && `${t('sg.lot')} ${c.choice.lot}`, c.pages > 0 && t('sg.pages', { n: c.pages })].filter(Boolean).join(t('sg.sep'))}</Typography>
              <Typography variant="caption" color="primary.main" sx={{ display: 'block', mb: 1.5 }}>{t(confirming ? 'sg.stage.material' : 'sg.stage.results')}</Typography>
              {failure('material') === 'state_changed' || failure('review') === 'state_changed' || failure('accept') === 'state_changed' ? <Alert severity="warning" sx={{ mb: 2 }}>{text.error('state_changed')}</Alert> : null}
              {confirming ? <ConfirmMaterial key={c.case_id} c={c} config={conf} text={text} busy={run.isPending} error={failure('material')}
                onConfirm={(choice) => run.mutate({ kind: 'material', call: () => spec.material(c, who, choice) }, { onSuccess: () => { if (rematerial) goUp(address(c.case_id)) } })} />
                : <>{withAi && !c.sign_off && <AiRun key={`ai-run-${c.case_id}`} c={c} ai={ai.data!} plan={plan.data} text={text} busy={aiRun.isPending} onRun={(consent, again) => aiRun.mutate({ c, consent, again })}
                  error={aiRun.isError ? code(aiRun.error) : plan.isError ? code(plan.error) : null} />}
                <Results key={`results-${c.case_id}`} c={c} config={conf} text={text} busy={run.isPending} error={failure('review') ?? failure('sign')}
                  suggested={pending} aiItem={(f) => result?.items.find((i) => i.ctq_id === f.ctq_id)}
                  aid={(f, manual) => {
                    const item = result?.items.find((i) => i.ctq_id === f.ctq_id)
                    const review = c.reviews[f.ctq_id]
                    return item && (!review || review.origin) && <AiSuggestion key={`ai-${f.ctq_id}-${c.seq}-${result?.runs ?? 1}`} c={c} f={f} item={item} result={result!} text={text} busy={run.isPending} error={failure('accept')} manual={manual}
                      onAccept={(reason, confirmed, basis, reading, decision) => run.mutate({ kind: 'accept', call: () => spec.aiAccept(c, who, f.ctq_id, reason, confirmed, basis, reading, decision) })} />
                  }}
                  onReview={(input) => run.mutate({ kind: 'review', call: () => spec.review(c, who, input) })}
                  onSignOff={() => run.mutate({ kind: 'sign', call: () => spec.signOff(c, who) })}
                  onRematerial={() => (Object.keys(c.reviews).length ? setAsk('rematerial') : navigate(`${address(c.case_id)}&change=1`))} /></>}
            </>}
      </Box>
      {showDemos && <Demos method={method} blank={blank} text={text} busy={run.isPending && run.variables.kind === 'demo'} error={failure('demo')}
        onTry={(id) => run.mutate({ kind: 'demo', call: () => demo(id) }, openWhenReady)} />}
      <Stack spacing={2.5} component="aside" sx={{ minWidth: 0 }}>
        {Boolean(list.data?.length) && <Paper sx={{ p: 2 }} component="section" aria-label={t('sg.docs')}>
          <Typography variant="h4" component="h2">{t('sg.docs')}</Typography>
          <List dense disablePadding>{list.data!.map((d) => <ListItemButton key={d.case_id} selected={d.case_id === openId} component={Link} to={address(d.case_id)} sx={{ borderRadius: 1, px: 1 }}>
            <ListItemText primary={d.file} secondary={t(`sg.stt.${d.status}`)} slotProps={{ primary: { sx: { overflowWrap: 'anywhere' } } }} />
          </ListItemButton>)}</List>
          <Button size="small" color="inherit" startIcon={<DeleteOutlineIcon />} onClick={() => setAsk('clear')}>{t('sg.clear')}</Button>
        </Paper>}
        <TextField size="small" label={t('sg.reviewer')} value={actor ?? t('sg.visitor')} onChange={(e) => setActor(e.target.value)} slotProps={{ htmlInput: { maxLength: 40 } }} />
      </Stack>
    </Box>
    <Dialog open={ask !== null} onClose={() => setAsk(null)}>
      <DialogContent><DialogContentText>{t(ask === 'clear' ? 'sg.clearAsk' : 'sg.rematerial')}</DialogContentText></DialogContent>
      <DialogActions>
        <Button color="inherit" onClick={() => setAsk(null)}>{t('sg.cancel')}</Button>
        <Button onClick={() => { if (ask === 'clear') clear.mutate(); else navigate(`${address(openId!)}&change=1`); setAsk(null) }}>{t(ask === 'clear' ? 'sg.clear' : 'sg.otherMaterial')}</Button>
      </DialogActions>
    </Dialog>
  </>
}
