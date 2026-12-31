import { Alert, Box, Button, Checkbox, Chip, FormControlLabel, LinearProgress, MenuItem, Paper, Radio, RadioGroup, Stack, Step, StepButton, Stepper, TextField, Typography } from '@mui/material'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { spec, SpecError } from '../../api/specguard'
import type { FileKind, ItemDraft, ItemName, MaterialSetting, Setup, SetupOptions, Source } from '../../api/specguard'
import { useGoUp } from '../../lib/navigation'
import { LimitFields } from './EditItem'
import { limitFilled, limitText, unitText, useSpecText } from './format'

const KINDS: FileKind[] = ['COMPANY_SPEC', 'SUPPLIER_DATASHEET', 'COA_OR_CERT']
const SHAPES = ['MIN', 'MAX', 'RANGE', 'NOMINAL_TOL', 'CATEGORICAL', 'ATTESTATION'] as const
const STEPS = ['sg.new.s1', 'sg.new.s2', 'sg.new.s3', 'sg.new.s4']
const EMPTY: ItemDraft = { name_en: '', name_zh: '', shape: 'MIN', unit: '', other_unit: '', critical: false, names: [], limits: null, limit_source: null, limit_confirmed: false, unusual_ok: false }
const numeric = (i: ItemDraft) => i.shape !== 'CATEGORICAL' && i.shape !== 'ATTESTATION'
type Need = 'name' | 'unit' | 'limit' | 'confirm'
/** What a person still has to do for this item, in the order of the fields. */
function needs(i: ItemDraft, units: string[]): Need[] {
  const open: Need[] = []
  if (!(i.name_zh || i.name_en).trim()) open.push('name')
  if (numeric(i) && !units.includes(i.unit)) open.push('unit')
  if (!limitFilled(i.shape, i.limits)) open.push('limit')
  else if (!i.limit_confirmed) open.push('confirm')
  return open
}

/** Four steps from a name to the trial. The AI only proposes; a person answers every question. */
export default function NewMaterial({ start, options, me, onClose, onStarted }: {
  start: Setup; options: SetupOptions; me: string | null; onClose: () => void; onStarted: (m: MaterialSetting) => void
}) {
  const text = useSpecText()
  const { t, zh } = text
  const [s, setS] = useState(start)
  // The step is part of the address, so that Back leads to the step before. A step whose answers are missing is not shown.
  const [query] = useSearchParams()
  const navigate = useNavigate()
  const { goUp } = useGoUp()
  const itemsReady = s.items.length > 0 && s.name_en.trim() !== '' && s.items.every((i) => needs(i, options.units).length === 0)
  const namesReady = s.items.every((i) => i.names.every((n) => n.answer !== null))
  const lastStep = !itemsReady ? 1 : !namesReady ? 2 : 3
  const step = Math.min(Number(query.get('step')) || 0, lastStep)
  const setStep = (next: number) => {
    const address = `/specguard/settings?setup=${s.id}&step=${next}`
    if (next < step) goUp(address)
    else if (next > step) navigate(address)
  }
  const [kind, setKind] = useState<FileKind>('COMPANY_SPEC')
  const [consent, setConsent] = useState(false)
  const [products, setProducts] = useState<Record<string, string>>({})
  const [read, setRead] = useState(false)
  const [who, setWho] = useState(me ?? '')
  const [reason, setReason] = useState('')
  // The page keeps the newest state for going back and forth; typed answers are saved also when the person leaves with Back.
  const client = useQueryClient()
  const unsaved = useRef(false), latest = useRef(s)
  useEffect(() => { latest.current = s; if (client.getQueryData(['sg', 'setup', s.id])) client.setQueryData(['sg', 'setup', s.id], s) }, [client, s])
  useEffect(() => () => {
    if (!unsaved.current) return
    unsaved.current = false
    void spec.setupSave(latest.current).catch(() => undefined)
  }, [step])
  const files = useMutation({ mutationFn: (call: () => Promise<Setup>) => call(), onSuccess: (now) => setS((old) => ({ ...old, files: now.files })) })
  const ask = useMutation({ mutationFn: () => spec.setupPropose(s.id, consent), onSuccess: (now) => { setS(now); setStep(1) } })
  const check = useMutation({ mutationFn: () => spec.setupCheck(s.id, products), onSuccess: () => setRead(false) })
  const begin = useMutation({ mutationFn: () => spec.setupStart(s.id, who.trim(), reason.trim() || t('sg.set.noReason')), onSuccess: onStarted })
  const keep = useMutation({ mutationFn: ({ next }: { next: number }) => spec.setupSave(s).then(() => next), onSuccess: (next) => { unsaved.current = false; check.reset(); begin.reset(); setStep(next) } })
  /** A change by the person: not saved yet, and an earlier check no longer holds. */
  const edit = (next: (old: Setup) => Setup) => { unsaved.current = true; check.reset(); begin.reset(); setS(next) }
  const later = () => { unsaved.current = false; void spec.setupSave(s).then(onClose, onClose) }
  const go = (next: number) => { files.reset(); ask.reset(); keep.mutate({ next }) }
  const busy = files.isPending || ask.isPending || keep.isPending || check.isPending || begin.isPending
  const problem = files.error ?? ask.error ?? keep.error ?? check.error ?? begin.error
  const change = (n: number, more: Partial<ItemDraft>) => edit((old) => ({ ...old, items: old.items.map((i, k) => (k === n ? { ...i, ...more } : i)) }))
  const nameOf = (i: ItemDraft) => (zh ? i.name_zh || i.name_en : i.name_en || i.name_zh) || t('sg.new.unnamed')
  const place = (x: Source) => t('sg.new.source', { file: x.file, place: x.page ? t('sg.new.page', { n: x.page }) : x.cell ?? '' })
  const open = s.items.flatMap((i) => i.names).filter((n) => n.answer === null).length
  const unfinished = s.items.map((i, n) => ({ key: n, name: `${n + 1}. ${nameOf(i)}`, need: needs(i, options.units) })).filter((x) => x.need.length > 0)
  const complete = s.items.length > 0 && unfinished.length === 0
  const needText = (need: Need[]) => need.map((k) => t(`sg.new.need.${k}`)).join(t('sg.sep'))
  const suppliers = s.files.filter((f) => f.kind !== 'COMPANY_SPEC')
  const list = (items: ItemName[]) => items.map((u) => text.item(u)).join(t('sg.sep'))
  const nav = (next: boolean) => <Stack direction="row" sx={{ gap: 1, mt: 3 }}>
    {step > 0 && <Button color="inherit" disabled={busy} onClick={() => go(step - 1)}>{t('sg.new.back')}</Button>}
    {step < 3 && <Button variant="contained" disabled={busy || !next} onClick={() => go(step + 1)}>{t('sg.new.next')}</Button>}
  </Stack>

  return <Paper variant="outlined" component="section" aria-label={t('sg.new.title')} sx={{ p: { xs: 2, sm: 3 } }}>
    <Stack direction="row" sx={{ alignItems: 'center', gap: 1, mb: 2 }}>
      <Typography variant="h3" sx={{ flex: 1 }}>{t('sg.new.title')}：{s.name}</Typography>
      <Button size="small" color="inherit" disabled={busy} onClick={later}>{t('sg.new.later')}</Button>
    </Stack>
    <Stepper nonLinear activeStep={step} sx={{ mb: 3, flexWrap: 'wrap', rowGap: 1 }}>{STEPS.map((k, n) => <Step key={k} completed={n < step}>
      <StepButton disabled={busy || n > step} onClick={() => go(n)}>{t(k)}</StepButton></Step>)}</Stepper>
    {busy && <LinearProgress aria-label={t('sg.busy')} sx={{ mb: 2 }} />}
    {problem && <Alert severity="warning" role="alert" sx={{ mb: 2 }}>{problem instanceof SpecError && problem.item ? `${problem.item}：` : ''}{text.error(problem instanceof SpecError ? problem.code : 'else')}</Alert>}

    {step === 0 && <>
      <Typography sx={{ mb: 2 }}>{t('sg.new.filesP')}</Typography>
      <RadioGroup value={kind} aria-label={t('sg.new.kind')} onChange={(e) => setKind(e.target.value as FileKind)}>
        {KINDS.map((k) => <FormControlLabel key={k} value={k} control={<Radio size="small" />} label={t(`sg.new.k.${k}`)} />)}
      </RadioGroup>
      <Button component="label" variant="outlined" disabled={busy || s.files.length >= 5} sx={{ mt: 1 }}>{t('sg.new.addFile')}
        <Box component="input" type="file" accept=".pdf,.docx,.xlsx,.csv" aria-label={t('sg.new.addFile')} sx={{ position: 'absolute', width: 1, height: 1, opacity: 0 }}
          onChange={(e: React.ChangeEvent<HTMLInputElement>) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) files.mutate(() => spec.setupFile(s.id, f, kind)) }} /></Button>
      <Stack component="ul" sx={{ listStyle: 'none', p: 0, my: 2, gap: 1 }}>{s.files.map((f) => <Stack component="li" direction="row" key={f.stored} sx={{ gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
        <Typography variant="body2" sx={{ overflowWrap: 'anywhere' }}>{f.name}</Typography><Chip size="small" label={t(`sg.new.short.${f.kind}`)} />
        {!f.readable && <Typography variant="body2" color="warning">{t('sg.noText')}</Typography>}
        <Button size="small" color="inherit" disabled={busy} onClick={() => files.mutate(() => spec.setupFileRemove(s.id, f.stored))}>{t('sg.removeFile')}</Button>
      </Stack>)}</Stack>
      {options.ai ? <>
        {s.files.length > 0 && <FormControlLabel control={<Checkbox checked={consent} onChange={(e) => setConsent(e.target.checked)} />} label={t('sg.new.consent')} />}
        {s.items.length > 0 && <Alert severity="info" sx={{ my: 1 }}>{t('sg.new.again')}</Alert>}
        <Stack direction="row" sx={{ gap: 1, mt: 1, flexWrap: 'wrap' }}>
          <Button variant="contained" disabled={busy || (s.files.length > 0 && !consent)} onClick={() => ask.mutate()}>{ask.isPending ? t('sg.new.asking') : t('sg.new.ask')}</Button>
          <Button disabled={busy} onClick={() => go(1)}>{t(s.items.length ? 'sg.new.next' : 'sg.new.self')}</Button>
        </Stack>
        {s.files.length === 0 && <Typography variant="body2" color="textSecondary" sx={{ mt: 1 }}>{t('sg.new.askNoFiles')}</Typography>}</> : <><Alert severity="info" sx={{ mb: 1 }}>{t(options.ai_after_sign_in ? 'sg.new.aiSignIn' : 'sg.new.noAi')}</Alert><Button variant="contained" disabled={busy} onClick={() => go(1)}>{t('sg.new.self')}</Button></>}
    </>}

    {step === 1 && <>
      <Typography sx={{ mb: 2 }}>{t('sg.new.itemsP')}</Typography>
      {s.ai && <Alert severity="info" sx={{ mb: 2 }}>{t(s.ai.documents ? 'sg.new.fromFiles' : 'sg.new.fromAi')}</Alert>}
      {s.dropped.length > 0 && <Alert severity="warning" sx={{ mb: 2 }}>{t('sg.new.dropped', { items: s.dropped.map((d) => d.item).join(t('sg.sep')) })}</Alert>}
      <Stack direction={{ xs: 'column', sm: 'row' }} sx={{ gap: 1.5, mb: 2 }}>
        <TextField size="small" label={t('sg.new.nameZh')} value={s.name_zh} onChange={(e) => edit((old) => ({ ...old, name_zh: e.target.value }))} slotProps={{ htmlInput: { maxLength: 80 } }} />
        <TextField size="small" required label={t('sg.new.nameEn')} value={s.name_en} onChange={(e) => edit((old) => ({ ...old, name_en: e.target.value }))} slotProps={{ htmlInput: { maxLength: 80 } }} />
      </Stack>
      <Stack sx={{ gap: 1.5 }}>{s.items.map((i, n) => <Paper key={n} variant="outlined" role="group" aria-label={nameOf(i)} sx={{ p: 2, borderColor: needs(i, options.units).length === 0 ? 'success.main' : 'divider' }}>
        <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr', md: '1fr 1fr 1fr 120px' }, gap: 1.5 }}>
          <TextField size="small" label={t('sg.new.itemZh')} value={i.name_zh} onChange={(e) => change(n, { name_zh: e.target.value })} slotProps={{ htmlInput: { maxLength: 80 } }} />
          <TextField size="small" label={t('sg.new.itemEn')} value={i.name_en} onChange={(e) => change(n, { name_en: e.target.value })} slotProps={{ htmlInput: { maxLength: 80 } }} />
          <TextField select size="small" label={t('sg.new.shape')} value={i.shape} onChange={(e) => change(n, { shape: e.target.value as ItemDraft['shape'], limits: null, limit_source: null, limit_confirmed: false, unusual_ok: false })}>
            {SHAPES.map((k) => <MenuItem key={k} value={k}>{t(`sg.new.shape.${k}`)}</MenuItem>)}</TextField>
          {numeric(i) && <TextField select required size="small" label={t('sg.new.unit')} value={i.unit === 'OTHER' ? '' : i.unit} onChange={(e) => change(n, { unit: e.target.value, limit_confirmed: false, unusual_ok: false })}>
            {options.units.map((u) => <MenuItem key={u} value={u}>{unitText(u) || t('sg.new.noUnit')}</MenuItem>)}</TextField>}
        </Box>
        {numeric(i) && i.unit === 'OTHER' && <Alert severity="warning" sx={{ mt: 1.5 }}>{t('sg.new.otherUnit', { unit: i.other_unit || '?' })}</Alert>}
        <Box sx={{ mt: 2 }}><LimitFields shape={i.shape} unit={i.unit === 'OTHER' ? '' : i.unit} value={i.limits ?? {}} onChange={(limits) => change(n, { limits, limit_confirmed: true, unusual_ok: false })} /></Box>
        {i.limit_source ? <Typography variant="body2" color="textSecondary" sx={{ mt: 1, overflowWrap: 'anywhere' }}>{place(i.limit_source)}「{i.limit_source.quote}」</Typography>
          : !i.limits && <Typography variant="body2" color="textSecondary" sx={{ mt: 1 }}>{t('sg.new.noLimit')}</Typography>}
        {/* A new unit gives the number another meaning, so a typed limit needs the box as well. */}
        {limitFilled(i.shape, i.limits) && <FormControlLabel control={<Checkbox checked={i.limit_confirmed} onChange={(e) => change(n, { limit_confirmed: e.target.checked })} />} label={t('sg.new.limitOk')} />}
        <Stack direction="row" sx={{ alignItems: 'center', flexWrap: 'wrap', columnGap: 2 }}>
          <FormControlLabel control={<Checkbox checked={i.critical} onChange={(e) => change(n, { critical: e.target.checked })} />} label={t('sg.set.critical')} />
          {((problem instanceof SpecError && problem.code === 'setting_unusual') || i.unusual_ok) && numeric(i) && <FormControlLabel control={<Checkbox checked={i.unusual_ok} onChange={(e) => change(n, { unusual_ok: e.target.checked })} />} label={t('sg.set.unusual')} />}
          <Button size="small" color="inherit" onClick={() => edit((old) => ({ ...old, items: old.items.filter((_, k) => k !== n) }))}>{t('sg.new.remove')}</Button>
        </Stack>
        {needs(i, options.units).length > 0 && <Typography variant="body2" color="warning" sx={{ mt: 0.5 }}>{t('sg.new.need', { what: needText(needs(i, options.units)) })}</Typography>}
      </Paper>)}</Stack>
      <Button sx={{ mt: 1.5 }} disabled={s.items.length >= 30} onClick={() => edit((old) => ({ ...old, items: [...old.items, EMPTY] }))}>{t('sg.new.addItem')}</Button>
      {(!complete || !s.name_en.trim()) && <Alert severity="info" sx={{ mt: 1.5 }}>{t('sg.new.incomplete')}
        <Box component="ul" sx={{ my: 0.5, pl: 2.5 }}>
          {!s.name_en.trim() && <li>{t('sg.new.need.nameEn')}</li>}
          {s.items.length === 0 && <li>{t('sg.new.need.item')}</li>}
          {unfinished.map((x) => <li key={x.key}>{t('sg.new.needOf', { item: x.name, what: needText(x.need) })}</li>)}
        </Box></Alert>}
      {nav(complete && s.name_en.trim() !== '')}
    </>}

    {step === 2 && <>
      <Typography sx={{ mb: 2 }}>{t('sg.new.namesP')}</Typography>
      {s.items.every((i) => i.names.length === 0) && <Alert severity="info">{t('sg.new.noNames')}</Alert>}
      <Stack sx={{ gap: 2 }}>{s.items.map((i, n) => <Box key={n}>
        <Typography variant="h4" sx={{ mb: 0.5 }}>{nameOf(i)}</Typography>
        {i.names.map((x, k) => <Paper key={k} variant="outlined" sx={{ px: 2, py: 1, mb: 1 }}>
          <Typography id={`sg-n-${n}-${k}`}>{t('sg.new.same', { name: x.text, item: nameOf(i) })}</Typography>
          <Typography variant="body2" color="textSecondary" sx={{ overflowWrap: 'anywhere' }}>{x.typed ? t('sg.new.typed') : x.source ? `${place(x.source)}「${x.source.quote}」` : t('sg.new.notSeen')}</Typography>
          <RadioGroup row aria-labelledby={`sg-n-${n}-${k}`} value={x.answer ?? ''} onChange={(e) => change(n, { names: i.names.map((y, m) => (m === k ? { ...y, answer: e.target.value as 'YES' | 'NO' | 'LATER' } : y)) })}>
            {['YES', 'NO', 'LATER'].map((a) => <FormControlLabel key={a} value={a} control={<Radio size="small" />} label={t(`sg.new.a.${a}`)} />)}</RadioGroup>
        </Paper>)}
        <AddName label={t('sg.new.addName', { item: nameOf(i) })} button={t('sg.new.addNameB')} onAdd={(name) => change(n, { names: [...i.names.filter((x) => x.text !== name), { text: name, source: null, typed: true, answer: 'YES' }] })} />
      </Box>)}</Stack>
      {open > 0 && <Typography variant="body2" color="textSecondary">{t('sg.new.openNames', { n: open })}</Typography>}
      {nav(open === 0)}
    </>}

    {step === 3 && <>
      <Typography sx={{ mb: 2 }}>{t(suppliers.length ? 'sg.new.readP' : 'sg.new.readNone')}</Typography>
      <Stack sx={{ gap: 1.5, maxWidth: 480 }}>{suppliers.map((f) => <TextField key={f.stored} size="small" label={t('sg.new.product', { file: f.name })} value={products[f.stored] ?? ''}
        onChange={(e) => { setProducts({ ...products, [f.stored]: e.target.value }); check.reset() }} slotProps={{ htmlInput: { maxLength: 80 } }} />)}</Stack>
      <Button variant={check.data ? 'outlined' : 'contained'} disabled={busy} sx={{ mt: 2 }} onClick={() => check.mutate()}>{t('sg.new.check')}</Button>
      {check.data && <Box sx={{ mt: 2 }}>
        {check.data.blocked ? <Alert severity="error">{t('sg.new.blocked')}</Alert> : <>
          <Alert severity="success">{t('sg.new.checked', { n: check.data.items })}</Alert>
          {suppliers.length > 0 && <Typography sx={{ mt: 2 }}>{t(check.data.readings.length ? 'sg.new.readings' : 'sg.new.noReadings', { n: check.data.read })}</Typography>}
          <Stack sx={{ gap: 1, mt: 1 }}>{check.data.readings.map((r) => <Paper key={r.file + r.ctq_id} variant="outlined" sx={{ px: 2, py: 1 }}>
            <Typography><b>{text.item(r)}</b> {limitText(r.value, r.value.comparator ?? '', r.unit)}</Typography>
            <Typography variant="body2" color="textSecondary" sx={{ overflowWrap: 'anywhere' }}>{place({ file: r.file, page: r.page, quote: r.quote })}「{r.quote}」</Typography></Paper>)}</Stack>
          {check.data.documents.filter((d) => d.unclear.length + d.missing.length > 0).map((d) => <Alert key={d.file} severity="warning" sx={{ mt: 1 }}><b>{d.file}</b>
            {d.unclear.length > 0 && <Typography variant="body2">{t('sg.new.unclear', { items: list(d.unclear) })}</Typography>}
            {d.missing.length > 0 && <Typography variant="body2">{t('sg.new.missing', { items: list(d.missing) })}</Typography>}</Alert>)}
          {check.data.readings.length > 0 && <FormControlLabel control={<Checkbox checked={read} onChange={(e) => setRead(e.target.checked)} />} label={t('sg.new.readOk')} />}
          <Alert severity="info" sx={{ mt: 2 }}>{t('sg.new.trialP')}</Alert>
          <Stack direction={{ xs: 'column', sm: 'row' }} sx={{ gap: 1.5, mt: 2 }}>
            {me === null && <TextField size="small" required label={t('sg.set.who')} value={who} onChange={(e) => setWho(e.target.value)} slotProps={{ htmlInput: { maxLength: 40 } }} />}
            <TextField size="small" fullWidth label={t('sg.new.reason')} value={reason} onChange={(e) => setReason(e.target.value)} slotProps={{ htmlInput: { maxLength: 300 } }} />
          </Stack>
          <Stack direction="row" sx={{ gap: 1, mt: 2 }}><Button variant="contained" disabled={busy || !who.trim() || (check.data.readings.length > 0 && !read)} onClick={() => begin.mutate()}>{t('sg.new.start')}</Button>
            <Button color="inherit" disabled={busy} onClick={later}>{t('sg.new.later')}</Button></Stack>
        </>}
      </Box>}
      {nav(false)}
    </>}
  </Paper>
}

/** A name that the person knows, for example from a document where nothing was found. */
function AddName({ label, button, onAdd }: { label: string; button: string; onAdd: (name: string) => void }) {
  const [name, setName] = useState('')
  return <Stack component="form" direction="row" sx={{ gap: 1 }} onSubmit={(e) => { e.preventDefault(); if (name.trim().length > 1) { onAdd(name.trim()); setName('') } }}>
    <TextField size="small" label={label} value={name} onChange={(e) => setName(e.target.value)} sx={{ minWidth: 0, width: 320 }} slotProps={{ htmlInput: { maxLength: 80 } }} />
    <Button type="submit" disabled={name.trim().length < 2}>{button}</Button>
  </Stack>
}
