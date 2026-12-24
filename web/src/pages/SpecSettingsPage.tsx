import { Alert, Box, Button, Chip, Dialog, DialogActions, DialogContent, DialogTitle, LinearProgress, Paper, Stack, Table, TableBody, TableCell, TableHead, TableRow, TextField, ToggleButton, ToggleButtonGroup, Typography } from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { openSession, spec, SpecError } from '../api/specguard'
import type { ItemEdit, MaterialSetting, SettingCheck, SettingItem } from '../api/specguard'
import PageHeader from '../components/PageHeader'
import EditItem from '../components/specguard/EditItem'
import { limitText, useSpecText } from '../components/specguard/format'

const STATUS = ['sg', 'admin'], ROWS = ['sg', 'admin', 'materials']
const codeOf = (e: unknown) => (e instanceof SpecError ? e.code : 'else')

/** The administrator adjusts limits and names; every save is a new version (local service only). */
export default function SpecSettingsPage() {
  const text = useSpecText()
  const { t } = text
  const client = useQueryClient()
  const [password, setPassword] = useState('')
  const [code, setCode] = useState<string | null>(null)
  const session = useQuery({ queryKey: ['sg', 'session'], queryFn: openSession, staleTime: Infinity, gcTime: 0, retry: 1 })
  const status = useQuery({ queryKey: STATUS, queryFn: spec.admin, enabled: session.isSuccess, retry: false })
  const open = status.data?.unlocked === true
  const rows = useQuery({ queryKey: ROWS, queryFn: spec.materials, enabled: open, retry: false })
  const chosen = code ?? rows.data?.[0]?.code ?? null
  const setting = useQuery({ queryKey: [...ROWS, chosen], queryFn: () => spec.setting(chosen!), enabled: open && chosen !== null, retry: false })
  const access = useMutation({
    mutationFn: (value: string | null) => (value === null ? spec.adminLock() : spec.adminUnlock(value)),
    onSuccess: (now) => {
      setPassword('')
      client.setQueryData(STATUS, now)
      if (!now.unlocked) client.removeQueries({ queryKey: ROWS })
    },
  })
  const failed = session.error ?? status.error ?? rows.error ?? setting.error
  // A service without this function answers "not found".
  const off = status.data?.configured === false || (status.error !== null && codeOf(status.error) !== 'network')
  const label = (m: { code: string; label: string }) => text.family(m.code, m.label)

  return <>
    <PageHeader id="spec-settings-title" title={t('sg.set.title')} />
    <Stack direction="row" sx={{ gap: 1, mb: 1.5 }}>
      <Button component={Link} to="/specguard" size="small">{t('sg.set.back')}</Button>
      {open && <Button size="small" color="inherit" onClick={() => access.mutate(null)}>{t('sg.set.lock')}</Button>}
    </Stack>
    <Typography color="textSecondary" sx={{ mb: 2, maxWidth: 820 }}>{t('sg.set.intro')}</Typography>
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
    {open && rows.data && <ToggleButtonGroup exclusive size="small" value={chosen} aria-label={t('sg.set.materials')} sx={{ flexWrap: 'wrap', mb: 2 }}
      onChange={(_, value: string | null) => value && setCode(value)}>
      {rows.data.map((m) => <ToggleButton key={m.code} value={m.code}>{label(m)}</ToggleButton>)}
    </ToggleButtonGroup>}
    {open && setting.data && <Material key={setting.data.code} data={setting.data} title={label(setting.data)}
      onSaved={(now) => { client.setQueryData([...ROWS, now.code], now); void client.invalidateQueries({ queryKey: ['sg', 'config'] }) }}
      onStale={(why) => { void client.invalidateQueries({ queryKey: why === 'admin_locked' ? STATUS : ROWS }) }} />}
  </>
}

function Material({ data, title, onSaved, onStale }: {
  data: MaterialSetting; title: string; onSaved: (now: MaterialSetting) => void; onStale: (code: string) => void
}) {
  const text = useSpecText()
  const { t, zh } = text
  const [edits, setEdits] = useState<ItemEdit[]>([])
  const [result, setResult] = useState<SettingCheck | null>(null)
  const [editing, setEditing] = useState<SettingItem | null>(null)
  const [back, setBack] = useState<number | null>(null)
  const [who, setWho] = useState('')
  const [reason, setReason] = useState('')
  const [saved, setSaved] = useState<number | null>(null)
  const reset = () => { setEdits([]); setResult(null) }
  const stale = (e: Error) => { if (['setting_changed', 'admin_locked'].includes(codeOf(e))) { reset(); setEditing(null); setBack(null); onStale(codeOf(e)) } }
  const check = useMutation({
    mutationFn: async (next: ItemEdit[]) => ({ next, result: await spec.settingCheck(data, next) }),
    onSuccess: (r) => { setEdits(r.next.filter((e) => r.result.changed.includes(e.ctq_id))); setResult(r.result); setEditing(null); setSaved(null) },
    onError: stale,
  })
  const save = useMutation({
    mutationFn: (version: number | null) => (version === null
      ? spec.settingSave(data, edits, who.trim(), reason.trim())
      : spec.settingRestore(data, version, who.trim(), reason.trim())),
    onSuccess: (now) => { reset(); setBack(null); setReason(''); setSaved(now.version); onSaved(now) },
    onError: stale,
  })
  const item = (id: string) => { const i = data.items.find((x) => x.ctq_id === id); return i ? text.known(`sg.ctq.${id}`, zh ? i.name_zh || i.name : i.name) : id }
  const outcome = (o: string) => t(`sg.out.${o}`)
  /** An item with its unsaved change, so the table shows what will be saved. */
  const now = (i: SettingItem): SettingItem => { const e = edits.find((x) => x.ctq_id === i.ctq_id); return e ? { ...i, ...e } : i }
  const signed = <Stack direction={{ xs: 'column', sm: 'row' }} sx={{ gap: 1.5, mt: 2 }}>
    <TextField size="small" required label={t('sg.set.who')} value={who} onChange={(e) => setWho(e.target.value)} slotProps={{ htmlInput: { maxLength: 40 } }} />
    <TextField size="small" required fullWidth label={t('sg.set.reason')} value={reason} onChange={(e) => setReason(e.target.value)} slotProps={{ htmlInput: { maxLength: 300 } }} />
  </Stack>
  const ready = who.trim() !== '' && reason.trim() !== '' && !save.isPending
  const problem = save.error ?? (editing ? null : check.error)

  return <>
    <Stack direction="row" sx={{ alignItems: 'center', gap: 1, mb: 1 }}>
      <Typography variant="h3">{title}</Typography><Chip size="small" label={t('sg.set.version', { n: data.version })} />
    </Stack>
    {saved !== null && <Alert severity="success" sx={{ mb: 2 }}>{t('sg.set.saved', { n: saved })}</Alert>}
    {problem && back === null && <Alert severity="warning" role="alert" sx={{ mb: 2 }}>{text.error(codeOf(problem))}</Alert>}
    {edits.length > 0 && result && <Paper variant="outlined" component="section" aria-label={t('sg.set.pending', { n: edits.length })} sx={{ p: 2, mb: 2, borderColor: 'primary.main' }}>
      <Typography sx={{ fontWeight: 700 }}>{t('sg.set.pending', { n: edits.length })}</Typography>
      <Typography variant="body2" color="textSecondary">{edits.map((e) => item(e.ctq_id)).join(zh ? '、' : ', ')}</Typography>
      <Typography variant="body2" sx={{ mt: 1 }}>{t(result.documents === 0 ? 'sg.set.noSamples' : result.effects.length ? 'sg.set.effects' : 'sg.set.noEffect', { n: result.documents })}</Typography>
      {result.effects.length > 0 && <Box component="ul" sx={{ my: 0.5, pl: 3 }}>{result.effects.map((e) => <Typography component="li" variant="body2" key={e.file + e.ctq_id}>
        {t('sg.set.effect', { file: e.file, item: item(e.ctq_id), before: outcome(e.before), after: outcome(e.after) })}</Typography>)}</Box>}
      {result.blocked ? <Alert severity="error" sx={{ mt: 1 }}>{t('sg.set.blocked')}</Alert> : signed}
      <Stack direction="row" sx={{ gap: 1, mt: 2 }}>
        {!result.blocked && <Button variant="contained" disabled={!ready} onClick={() => save.mutate(null)}>{t('sg.set.save')}</Button>}
        <Button color="inherit" disabled={save.isPending} onClick={reset}>{t('sg.set.discard')}</Button>
      </Stack>
    </Paper>}
    <Paper variant="outlined" sx={{ overflowX: 'auto', mb: 3 }}>
      <Table size="small">
        <TableHead><TableRow><TableCell>{t('sg.set.item')}</TableCell><TableCell>{t('sg.set.limit')}</TableCell><TableCell>{t('sg.set.names')}</TableCell><TableCell /></TableRow></TableHead>
        <TableBody>{data.items.map(now).map((i) => {
          const limits = Object.entries(i.limits), same = new Set(limits.map(([, v]) => JSON.stringify(v))).size === 1
          return <TableRow key={i.ctq_id} selected={edits.some((e) => e.ctq_id === i.ctq_id)}>
            <TableCell sx={{ minWidth: 130 }}>{item(i.ctq_id)}{i.critical && <Chip size="small" variant="outlined" label={t('sg.crit')} sx={{ ml: 1 }} />}</TableCell>
            <TableCell sx={{ minWidth: 150 }}>{(same && limits.length === Object.keys(data.variants).length ? limits.slice(0, 1) : limits).map(([v, x], _, shown) =>
              <Box key={v}>{limitText(x, i.shape, i.unit)}{shown.length < limits.length || Object.keys(data.variants).length === 1 ? null
                : <Typography variant="caption" color="textSecondary" sx={{ display: 'block' }}>{data.variants[v]}</Typography>}</Box>)}</TableCell>
            <TableCell sx={{ minWidth: 200 }}>{[...i.names_zh, ...i.names_en].join(zh ? '、' : ', ')}</TableCell>
            <TableCell align="right"><Button size="small" aria-label={t('sg.set.editOf', { item: item(i.ctq_id) })} onClick={() => { check.reset(); setEditing(i) }}>{t('sg.set.edit')}</Button></TableCell>
          </TableRow>
        })}</TableBody>
      </Table>
    </Paper>
    <Typography variant="h3" sx={{ mb: 1 }}>{t('sg.set.history')}</Typography>
    <Stack component="ul" sx={{ listStyle: 'none', p: 0, m: 0, gap: 1 }}>{data.versions.map((v) => <Stack component="li" direction="row" key={v.version} sx={{ alignItems: 'center', gap: 1.5, flexWrap: 'wrap' }}>
      <Typography variant="body2"><b>{t('sg.set.version', { n: v.version })}</b> {new Date(v.changed_at).toLocaleString(zh ? 'zh-TW' : 'en')} {v.version === 1 ? t('sg.set.imported') : `${v.changed_by}：${v.reason}`}
        {v.restored_from !== null && ` (${t('sg.set.restoredFrom', { n: v.restored_from })})`}</Typography>
      {v.version === data.version ? <Chip size="small" color="success" variant="outlined" label={t('sg.set.inUse')} />
        : <Button size="small" onClick={() => { save.reset(); setBack(v.version) }}>{t('sg.set.restore')}</Button>}
    </Stack>)}</Stack>
    {editing && <EditItem key={editing.ctq_id} item={editing} name={item(editing.ctq_id)} variants={data.variants} busy={check.isPending} error={check.error ? codeOf(check.error) : null}
      onClose={() => setEditing(null)} onTry={(e) => check.mutate([...edits.filter((x) => x.ctq_id !== e.ctq_id), e])} />}
    <Dialog open={back !== null} onClose={() => setBack(null)} aria-labelledby="sg-restore" fullWidth maxWidth="sm">
      <DialogTitle id="sg-restore">{t('sg.set.restoreH', { n: back ?? '' })}</DialogTitle>
      <DialogContent><Typography variant="body2">{t('sg.set.restoreP', { n: back ?? '' })}</Typography>{signed}
        {save.error && <Alert severity="warning" role="alert" sx={{ mt: 2 }}>{text.error(codeOf(save.error))}</Alert>}</DialogContent>
      <DialogActions><Button color="inherit" onClick={() => setBack(null)}>{t('sg.cancel')}</Button>
        <Button variant="contained" disabled={!ready} onClick={() => save.mutate(back)}>{t('sg.set.restore')}</Button></DialogActions>
    </Dialog>
  </>
}
