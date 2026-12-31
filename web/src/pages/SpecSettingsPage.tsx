import { Alert, Box, Button, Chip, Dialog, DialogActions, DialogContent, DialogTitle, LinearProgress, Paper, Stack, Table, TableBody, TableCell, TableHead, TableRow, TextField, ToggleButton, ToggleButtonGroup, Typography } from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { openSession, spec, SpecError } from '../api/specguard'
import type { MaterialSetting, SettingItem, Setup } from '../api/specguard'
import PageHeader from '../components/PageHeader'
import { OPTIONS, useAccount } from '../components/specguard/account'
import { useGoUp, useOverlay } from '../lib/navigation'
import BlankStart from '../components/specguard/BlankStart'
import EditItem from '../components/specguard/EditItem'
import NameQuestions from '../components/specguard/NameQuestions'
import NewMaterial from '../components/specguard/NewMaterial'
import { limitText, useSpecText } from '../components/specguard/format'

const STATUS = ['sg', 'admin'], ROWS = ['sg', 'admin', 'materials'], DRAFTS = ['sg', 'admin', 'setups'], ASKED = ['sg', 'admin', 'questions']
const codeOf = (e: unknown) => (e instanceof SpecError ? e.code : 'else')

/** The administrator adjusts limits and names; every save is a new version (local service only). */
export default function SpecSettingsPage() {
  const text = useSpecText()
  const { t } = text
  const client = useQueryClient()
  const [password, setPassword] = useState('')
  // The material, the draft and the form for a new one are part of the address, so that Back works inside this page.
  const [query, setQuery] = useSearchParams()
  const { goUp, linkUp } = useGoUp()
  const [started, setStarted] = useState<string | null>(null) // the material that was just set up
  const code = started ?? query.get('material'), setupId = query.get('setup'), adding = query.has('new')
  const session = useQuery({ queryKey: ['sg', 'session'], queryFn: openSession, staleTime: Infinity, gcTime: 0, retry: 1 })
  const account = useAccount(session.isSuccess)
  const status = useQuery({ queryKey: STATUS, queryFn: spec.admin, enabled: session.isSuccess, retry: false })
  const open = status.data?.unlocked === true
  /** With accounts the settings belong to whoever uses the page, so nobody has to give a name. */
  const personal = Boolean(account.data), me = personal ? t(account.data?.email ? 'sg.me' : 'sg.visitor') : null
  const rows = useQuery({ queryKey: ROWS, queryFn: spec.materials, enabled: open, retry: false })
  // After signing in, the material that was shown may not exist.
  const gone = rows.isSuccess && !rows.isFetching && !rows.data.some((m) => m.code === code)
  const chosen = (gone ? null : code) ?? rows.data?.[0]?.code ?? null
  const setting = useQuery({ queryKey: [...ROWS, chosen], queryFn: () => spec.setting(chosen!), enabled: open && chosen !== null, retry: false })
  const options = useQuery({ queryKey: OPTIONS, queryFn: spec.setupOptions, enabled: open, retry: false })
  const drafts = useQuery({ queryKey: DRAFTS, queryFn: spec.setups, enabled: open, retry: false })
  const asked = useQuery({ queryKey: ASKED, queryFn: spec.questions, enabled: open, retry: false })
  const draftKey = (id: string) => ['sg', 'setup', id]
  const opened = useQuery({ queryKey: draftKey(setupId ?? ''), queryFn: () => spec.setup(setupId!), enabled: open && setupId !== null, staleTime: Infinity, retry: false })
  const draft = setupId === null ? null : opened.data ?? null // null as well when the draft is finished or deleted
  const list = open && !draft && !opened.isLoading
  const setAdding = (on: boolean) => setQuery(on ? { new: '1' } : {}, { replace: true })
  const [name, setName] = useState('')
  const [wipe, setWipe] = useState(false)
  const [remove, setRemove] = useState<string | null>(null)
  const openDraft = useMutation({ mutationFn: (call: () => Promise<Setup>) => call(), onSuccess: (now) => { client.setQueryData(draftKey(now.id), now); setName(''); setStarted(null); setQuery({ setup: now.id, step: now.items.length ? '1' : '0' }) } })
  const discard = useMutation({ mutationFn: spec.setupDiscard, onSuccess: (_, id) => { setRemove(null); client.removeQueries({ queryKey: draftKey(id) }); void client.invalidateQueries({ queryKey: DRAFTS }) } })
  // Leaves the setup by going back to the list, so that its steps are not in the way afterwards.
  const goToList = () => { if (setupId !== null) goUp('/specguard/settings', (address) => address.startsWith('/specguard/settings') && !address.includes('setup=')) }
  const access = useMutation({
    mutationFn: (value: string | null) => (value === null ? spec.adminLock() : spec.adminUnlock(value)),
    onSuccess: (now) => {
      setPassword('')
      client.setQueryData(STATUS, now)
      if (!now.unlocked) { goToList(); for (const queryKey of [ROWS, DRAFTS, ASKED, ['sg', 'setup']]) client.removeQueries({ queryKey }) }
    },
  })
  const again = () => { for (const queryKey of [ROWS, ASKED, ['sg', 'config']]) void client.invalidateQueries({ queryKey }) }
  const clear = useMutation({ mutationFn: spec.settingsClear, onSuccess: (left) => { setWipe(false); setStarted(null); setQuery({}, { replace: true }); client.setQueryData(ROWS, left); again() } })
  const save = useMutation({ mutationFn: spec.settingsExport, onSuccess: (all) => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(all, null, 2)], { type: 'application/json' }))
    const a = document.createElement('a'); a.href = url; a.download = 'specguard-settings.json'; a.click()
    URL.revokeObjectURL(url)
  } })
  const failed = session.error ?? status.error ?? rows.error ?? setting.error
  // A service without this function answers "not found".
  const off = status.data?.configured === false || (status.error !== null && codeOf(status.error) !== 'network')
  const label = (m: { code: string; label: string; label_zh: string }) => text.family(m.code, m)
  const closed = () => { goToList(); void client.invalidateQueries({ queryKey: DRAFTS }) }

  return <>
    <PageHeader id="spec-settings-title" title={t('sg.set.title')} />
    <Stack direction="row" sx={{ gap: 1, mb: 1.5 }}>
      <Button component={Link} {...linkUp('/specguard', (address) => address === '/specguard' || address === '/specguard/ai')} size="small">{t('sg.set.back')}</Button>
      {open && account.isSuccess && !personal && <Button size="small" color="inherit" onClick={() => access.mutate(null)}>{t('sg.set.lock')}</Button>}
    </Stack>
    <Typography color="textSecondary" sx={{ mb: 2, maxWidth: 820 }}>{t('sg.set.intro')}{account.data && !account.data.email && <Box component="span" sx={{ display: 'block', mt: 0.5 }}>{t('sg.acc.visitor')}</Box>}</Typography>
    {(session.isPending || status.isLoading) && <LinearProgress aria-label={t('sg.busy')} />}
    {failed && !off && <Alert severity="warning" role="alert">{text.error(codeOf(failed))}</Alert>}
    {off && <Alert severity="info">{t('sg.set.off')}</Alert>}
    {status.data?.configured && !open && <Paper variant="outlined" component="form" sx={{ p: 2.5, maxWidth: 420 }}
      onSubmit={(e) => { e.preventDefault(); access.mutate(password.trim()) }}>
      <Typography variant="h3" sx={{ mb: 2 }}>{t('sg.set.lockedH')}</Typography>
      <TextField fullWidth required type="password" autoComplete="off" label={t('sg.set.password')} value={password}
        onChange={(e) => setPassword(e.target.value)} slotProps={{ htmlInput: { maxLength: 200 } }} />
      {access.error && <Alert severity="warning" role="alert" sx={{ mt: 2 }}>{text.error(codeOf(access.error))}</Alert>}
      <Button type="submit" variant="contained" sx={{ mt: 2 }} disabled={access.isPending || !password.trim()}>{t('sg.set.open')}</Button>
    </Paper>}
    {open && draft && options.data && <NewMaterial key={draft.id} start={draft} options={options.data} me={me} onClose={closed}
      onStarted={(m) => { closed(); client.removeQueries({ queryKey: draftKey(draft.id) }); setStarted(m.code); client.setQueryData([...ROWS, m.code], m); for (const queryKey of [ROWS, ASKED, ['sg', 'config']]) void client.invalidateQueries({ queryKey }) }} />}
    {list && <>
      {asked.data && <NameQuestions rows={asked.data} me={me} onAnswered={(left, yes) => { client.setQueryData(ASKED, left); if (yes) { void client.invalidateQueries({ queryKey: ROWS }); void client.invalidateQueries({ queryKey: ['sg', 'config'] }) } }} />}
      {options.data && <Box sx={{ mb: 3 }}>
        {(openDraft.error ?? discard.error) && <Alert severity="warning" role="alert" sx={{ mb: 1 }}>{text.error(codeOf(openDraft.error ?? discard.error))}</Alert>}
        {adding ? <Stack component="form" direction={{ xs: 'column', sm: 'row' }} sx={{ gap: 1 }} onSubmit={(e) => { e.preventDefault(); openDraft.mutate(() => spec.setupBegin(name.trim())) }}>
          <TextField autoFocus required size="small" label={t('sg.new.name')} value={name} onChange={(e) => setName(e.target.value)} slotProps={{ htmlInput: { minLength: 2, maxLength: 80 } }} />
          <Button type="submit" variant="contained" disabled={openDraft.isPending || name.trim().length < 2}>{t('sg.new.begin')}</Button>
          <Button color="inherit" onClick={() => setAdding(false)}>{t('sg.cancel')}</Button>
        </Stack> : rows.data?.length === 0 ? <BlankStart onAdd={() => setAdding(true)} />
          : <Button variant="outlined" onClick={() => setAdding(true)}>{t('sg.new.add')}</Button>}
        {drafts.data?.map((d) => <Stack key={d.id} direction="row" sx={{ alignItems: 'center', gap: 1, mt: 1, flexWrap: 'wrap' }}>
          <Typography variant="body2">{t('sg.new.draft', { name: d.name })}</Typography>
          <Button size="small" disabled={openDraft.isPending} onClick={() => openDraft.mutate(() => spec.setup(d.id))}>{t('sg.new.continue')}</Button>
          {remove === d.id ? <Button size="small" color="error" disabled={discard.isPending} onClick={() => discard.mutate(d.id)}>{t('sg.new.discardSure')}</Button>
            : <Button size="small" color="inherit" onClick={() => setRemove(d.id)}>{t('sg.new.discard')}</Button>}
        </Stack>)}
      </Box>}
    </>}
    {list && Boolean(rows.data?.length) && <ToggleButtonGroup exclusive size="small" value={chosen} aria-label={t('sg.set.materials')} sx={{ flexWrap: 'wrap', mb: 2 }}
      onChange={(_, value: string | null) => { if (value) { setStarted(null); setQuery({ material: value }) } }}>
      {rows.data!.map((m) => <ToggleButton key={m.code} value={m.code}>{label(m)}</ToggleButton>)}
    </ToggleButtonGroup>}
    {list && setting.data && <Material key={setting.data.code} data={setting.data} title={label(setting.data)} me={me} started={started === setting.data.code}
      onSaved={(now) => { client.setQueryData([...ROWS, now.code], now); void client.invalidateQueries({ queryKey: ['sg', 'config'] }) }}
      onStale={(why) => { void client.invalidateQueries({ queryKey: why === 'admin_locked' ? STATUS : ROWS }) }} />}
    {list && personal && Boolean(rows.data?.length) && <Stack direction="row" sx={{ gap: 1, mt: 4, flexWrap: 'wrap' }}>
      <Button size="small" disabled={save.isPending} onClick={() => save.mutate()}>{t('sg.acc.export')}</Button>
      <Button size="small" color="error" onClick={() => { clear.reset(); setWipe(true) }}>{t('sg.acc.clear')}</Button>
    </Stack>}
    <Dialog open={wipe} onClose={() => setWipe(false)} aria-labelledby="sg-wipe">
      <DialogTitle id="sg-wipe">{t('sg.acc.clearH')}</DialogTitle>
      <DialogContent><Typography variant="body2">{t('sg.acc.clearP')}</Typography>
        {clear.error && <Alert severity="warning" role="alert" sx={{ mt: 2 }}>{text.error(codeOf(clear.error))}</Alert>}</DialogContent>
      <DialogActions><Button color="inherit" onClick={() => setWipe(false)}>{t('sg.cancel')}</Button>
        <Button color="error" variant="contained" disabled={clear.isPending} onClick={() => clear.mutate()}>{t('sg.acc.clear')}</Button></DialogActions>
    </Dialog>
  </>
}

function Material({ data, title, me, started, onSaved, onStale }: {
  data: MaterialSetting; title: string; me: string | null; started: boolean; onSaved: (now: MaterialSetting) => void; onStale: (code: string) => void
}) {
  const text = useSpecText()
  const { t, zh } = text
  const [form, showForm, hideForm] = useOverlay('item')
  const [chosen, setChosen] = useState<SettingItem | null>(null)
  const editing = form ? chosen : null
  const [back, setBack] = useState<number | null>(null)
  const [who, setWho] = useState(me ?? '')
  const [reason, setReason] = useState('')
  const [done, setDone] = useState<string | null>(started ? '' : null) // the item just changed; '' for the whole material
  const [finishing, setFinishing] = useState(false)
  const stale = (e: Error) => { if (['setting_changed', 'admin_locked'].includes(codeOf(e))) { setBack(null); onStale(codeOf(e)) } }
  const save = useMutation({
    mutationFn: (version: number) => spec.settingRestore(data, version, who.trim(), why),
    onSuccess: (now) => { setBack(null); setReason(''); setDone(''); onSaved(now) },
    onError: stale,
  })
  const finish = useMutation({ mutationFn: () => spec.finishTrial(data, who.trim(), why),
    onSuccess: (now) => { setFinishing(false); setReason(''); setDone(''); onSaved(now) }, onError: stale })
  const item = (id: string) => { const i = data.items.find((x) => x.ctq_id === id); return i ? text.known(`sg.ctq.${id}`, zh ? i.name_zh || i.name : i.name) : id }
  const why = reason.trim() || t('sg.set.noReason')
  const signed = <Stack direction={{ xs: 'column', sm: 'row' }} sx={{ gap: 1.5, mt: 2 }}>
    {me === null && <TextField size="small" required label={t('sg.set.who')} value={who} onChange={(e) => setWho(e.target.value)} slotProps={{ htmlInput: { maxLength: 40 } }} />}
    <TextField size="small" fullWidth label={t('sg.set.reasonOptional')} value={reason} onChange={(e) => setReason(e.target.value)} slotProps={{ htmlInput: { maxLength: 300 } }} />
  </Stack>
  const ready = who.trim() !== '' && !save.isPending
  const finished = (label: string) => <Typography role="status" variant="body2" color="success" sx={{ fontWeight: 600 }}>✓ {label}</Typography>

  return <>
    <Stack direction="row" sx={{ alignItems: 'center', gap: 1, mb: 1 }}>
      <Typography variant="h3">{title}</Typography><Chip size="small" label={t('sg.set.version', { n: data.version })} />{data.trial && <Chip size="small" color="warning" label={t('sg.trial')} />}
    </Stack>
    {data.trial && <Paper variant="outlined" component="section" aria-label={t('sg.trial.title')} sx={{ p: 2, mb: 2 }}>
      <Typography sx={{ fontWeight: 700 }}>{t('sg.trial.title')}</Typography>
      <Typography variant="body2" sx={{ mb: 1 }}>{t('sg.trial.p')}</Typography>
      <Box component="ul" sx={{ m: 0, pl: 3 }}>{(['documents', 'suppliers', 'readings', 'critical'] as const).filter((k) => k !== 'critical' || data.items.some((i) => i.critical && i.shape !== 'ATTESTATION')).map((k) => <Typography component="li" variant="body2" key={k}>
        {t(`sg.trial.${k}`, { n: Math.min(data.trial![k], data.trial!.needed[k]), need: data.trial!.needed[k] })}</Typography>)}
        <Typography component="li" variant="body2">{t('sg.trial.wrong', { n: data.trial.wrong })}</Typography></Box>
      {data.trial.can_finish && <Button sx={{ mt: 1.5 }} variant="contained" onClick={() => { finish.reset(); setFinishing(true) }}>{t('sg.trial.finish')}</Button>}
    </Paper>}
    {done === '' && <Box sx={{ mb: 2 }}>{finished(t('sg.set.saved', { n: data.version }))}</Box>}
    <Paper variant="outlined" sx={{ overflowX: 'auto', mb: 3 }}>
      <Table size="small">
        <TableHead><TableRow><TableCell>{t('sg.set.item')}</TableCell><TableCell>{t('sg.set.limit')}</TableCell><TableCell>{t('sg.set.names')}</TableCell><TableCell /></TableRow></TableHead>
        <TableBody>{data.items.map((i) => {
          const limits = Object.entries(i.limits), same = new Set(limits.map(([, v]) => JSON.stringify(v))).size === 1
          return <TableRow key={i.ctq_id}>
            <TableCell sx={{ minWidth: 130 }}>{item(i.ctq_id)}{i.critical && <Chip size="small" variant="outlined" label={t('sg.crit')} sx={{ ml: 1 }} />}
              {done === i.ctq_id && finished(t('sg.set.itemSaved'))}</TableCell>
            <TableCell sx={{ minWidth: 150 }}>{(same && limits.length === Object.keys(data.variants).length ? limits.slice(0, 1) : limits).map(([v, x], _, shown) =>
              <Box key={v}>{limitText(x, i.shape, i.unit)}{shown.length < limits.length || Object.keys(data.variants).length === 1 ? null
                : <Typography variant="caption" color="textSecondary" sx={{ display: 'block' }}>{data.variants[v]}</Typography>}</Box>)}</TableCell>
            <TableCell sx={{ minWidth: 200 }}>{[...i.names_zh, ...i.names_en].join(zh ? '、' : ', ')}</TableCell>
            <TableCell align="right"><Button size="small" aria-label={t('sg.set.editOf', { item: item(i.ctq_id) })} onClick={() => { setDone(null); setChosen(i); showForm() }}>{t('sg.set.edit')}</Button></TableCell>
          </TableRow>
        })}</TableBody>
      </Table>
    </Paper>
    <Typography variant="h3" sx={{ mb: 1 }}>{t('sg.set.history')}</Typography>
    <Stack component="ul" sx={{ listStyle: 'none', p: 0, m: 0, gap: 1 }}>{data.versions.map((v) => <Stack component="li" direction="row" key={v.version} sx={{ alignItems: 'center', gap: 1.5, flexWrap: 'wrap' }}>
      <Typography variant="body2"><b>{t('sg.set.version', { n: v.version })}</b> {new Date(v.changed_at).toLocaleString(zh ? 'zh-TW' : 'en')} {v.reason === 'Imported from the shipped register' ? t('sg.set.imported') : `${v.changed_by}：${v.reason}`}
        {v.restored_from !== null && ` (${t('sg.set.restoredFrom', { n: v.restored_from })})`}</Typography>
      {v.version === data.version ? <Chip size="small" color="success" variant="outlined" label={t('sg.set.inUse')} />
        : <Button size="small" onClick={() => { save.reset(); setBack(v.version) }}>{t('sg.set.restore')}</Button>}
    </Stack>)}</Stack>
    {editing && <EditItem key={editing.ctq_id} data={data} item={editing} me={me} nameOf={item} onClose={hideForm}
      onDone={(next) => { hideForm(); setDone(editing.ctq_id); onSaved(next) }} onStale={(why) => { hideForm(); onStale(why) }} />}
    <Dialog open={finishing} onClose={() => setFinishing(false)} aria-labelledby="sg-finish" fullWidth maxWidth="sm">
      <DialogTitle id="sg-finish">{t('sg.trial.finishH')}</DialogTitle>
      <DialogContent><Typography variant="body2">{t('sg.trial.finishP')}</Typography>{signed}
        {finish.error && <Alert severity="warning" role="alert" sx={{ mt: 2 }}>{text.error(codeOf(finish.error))}</Alert>}</DialogContent>
      <DialogActions><Button color="inherit" onClick={() => setFinishing(false)}>{t('sg.cancel')}</Button>
        <Button variant="contained" disabled={!ready || finish.isPending} onClick={() => finish.mutate()}>{t('sg.trial.finish')}</Button></DialogActions>
    </Dialog>
    <Dialog open={back !== null} onClose={() => setBack(null)} aria-labelledby="sg-restore" fullWidth maxWidth="sm">
      <DialogTitle id="sg-restore">{t('sg.set.restoreH', { n: back ?? '' })}</DialogTitle>
      <DialogContent><Typography variant="body2">{t('sg.set.restoreP', { n: back ?? '' })}</Typography>{signed}
        {save.error && <Alert severity="warning" role="alert" sx={{ mt: 2 }}>{text.error(codeOf(save.error))}</Alert>}</DialogContent>
      <DialogActions><Button color="inherit" onClick={() => setBack(null)}>{t('sg.cancel')}</Button>
        <Button variant="contained" disabled={!ready} onClick={() => save.mutate(back!)}>{t('sg.set.restore')}</Button></DialogActions>
    </Dialog>
  </>
}
