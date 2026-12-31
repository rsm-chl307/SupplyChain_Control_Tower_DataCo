import { Alert, Autocomplete, Box, Button, Checkbox, Dialog, DialogActions, DialogContent, DialogTitle, FormControlLabel, InputAdornment, Stack, TextField, Typography } from '@mui/material'
import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { spec, SpecError } from '../../api/specguard'
import type { ItemEdit, MaterialSetting, SettingItem, SettingLimits } from '../../api/specguard'
import { limitFields, unitText, useSpecText } from './format'

const WORDS = { PASS: 1, FAIL: 1, NEEDS_REVIEW: 1, UNKNOWN: 1 }
const codeOf = (e: unknown) => (e instanceof SpecError ? e.code : 'else')

/** The buyer's requirement of one item, as a person would say it. */
export function LimitFields({ shape, unit, value: v, onChange }: { shape: string; unit: string; value: SettingLimits; onChange: (v: SettingLimits) => void }) {
  const { t } = useSpecText()
  const limit = (change: SettingLimits) => onChange({ ...v, ...change })
  return <>
    {shape === 'CATEGORICAL' && <NameList label={t('sg.set.allowed')} value={v.allowed ?? []} onChange={(allowed) => limit({ allowed })} />}
    {shape === 'ATTESTATION' && <TextField fullWidth multiline size="small" required label={t('sg.set.text')} value={v.text ?? ''} onChange={(e) => limit({ text: e.target.value })} slotProps={{ htmlInput: { maxLength: 300 } }} />}
    <Stack direction="row" sx={{ gap: 1.5 }}>{limitFields(shape, v).map(([key, label]) => <TextField key={key} size="small" required label={t(label)} value={v[key] ?? ''}
      onChange={(e) => limit({ [key]: e.target.value })}
      slotProps={{ htmlInput: { inputMode: 'decimal', maxLength: 20 }, input: { endAdornment: <InputAdornment position="end">{unitText(unit)}</InputAdornment> } }} />)}</Stack>
    {shape === 'NOMINAL_TOL' && <FormControlLabel control={<Checkbox size="small" checked={v.tol_plus !== undefined} onChange={(e) => onChange(e.target.checked
      ? { nominal: v.nominal, tol_plus: v.tol ?? '', tol_minus: v.tol ?? '' } : { nominal: v.nominal, tol: v.tol_plus ?? '' })} />} label={<Typography variant="body2">{t('sg.set.twoSided')}</Typography>} />}
  </>
}

function NameList({ label, value, onChange, hint }: { label: string; value: string[]; onChange: (v: string[]) => void; hint?: string }) {
  return <Autocomplete multiple freeSolo autoSelect options={[]} value={value}
    onChange={(_, v) => onChange(v)} renderInput={(params) => <TextField {...params} size="small" label={label} helperText={hint} />} />
}

/** One item in plain words. "Try" shows the effect on the sample documents; "Done" saves a new version. */
export default function EditItem({ data, item, me, nameOf, onClose, onDone, onStale }: {
  data: MaterialSetting; item: SettingItem; me: string | null; nameOf: (ctq: string) => string
  onClose: () => void; onDone: (now: MaterialSetting) => void; onStale: (code: string) => void
}) {
  const text = useSpecText()
  const { t } = text
  const [form, setForm] = useState<ItemEdit>({ ctq_id: item.ctq_id, critical: item.critical, names_en: item.names_en, names_zh: item.names_zh, limits: item.limits, unusual_ok: false })
  const [who, setWho] = useState(me ?? '')
  const [reason, setReason] = useState('')
  const onError = (e: Error) => { if (['setting_changed', 'admin_locked'].includes(codeOf(e))) onStale(codeOf(e)) }
  const check = useMutation({ mutationFn: () => spec.settingCheck(data, [form]), onError })
  const save = useMutation({ mutationFn: () => spec.settingSave(data, [form], who.trim(), reason.trim() || t('sg.set.noReason')), onSuccess: onDone, onError })
  const { variants } = data, several = Object.keys(variants).length > 1
  const busy = check.isPending || save.isPending, failed = save.error ?? check.error, error = failed ? codeOf(failed) : null
  const result = check.data
  const change = (more: Partial<ItemEdit>) => { check.reset(); if (error !== 'setting_unusual') save.reset(); setForm((f) => ({ ...f, ...more })) }
  const outcome = (o: string) => (o in WORDS ? t(`sg.out.${o}`) : o)
  return <Dialog open onClose={busy ? undefined : onClose} aria-labelledby="sg-edit-item" fullWidth maxWidth="sm">
    <form onSubmit={(e) => { e.preventDefault(); check.reset(); save.mutate() }}>
      <DialogTitle id="sg-edit-item">{t('sg.set.editOf', { item: nameOf(item.ctq_id) })}</DialogTitle>
      <DialogContent>
        <Stack sx={{ gap: 2, pt: 1 }}>
          {Object.entries(form.limits).map(([variant, v]) => <Box key={variant} role="group" aria-label={several ? variants[variant] : t('sg.set.limit')}>
            <Typography variant="body2" sx={{ fontWeight: 600, mb: 1 }}>{several ? variants[variant] : t('sg.set.limit')}</Typography>
            <LimitFields shape={item.shape} unit={item.unit} value={v} onChange={(next) => change({ unusual_ok: false, limits: { ...form.limits, [variant]: next } })} />
          </Box>)}
          <NameList label={t('sg.set.namesZh')} value={form.names_zh} onChange={(names_zh) => change({ names_zh })} />
          <NameList label={t('sg.set.namesEn')} value={form.names_en} onChange={(names_en) => change({ names_en })} hint={t('sg.set.namesHint')} />
          <FormControlLabel control={<Checkbox checked={form.critical} onChange={(e) => change({ critical: e.target.checked })} />} label={t('sg.set.critical')} />
          <Stack direction={{ xs: 'column', sm: 'row' }} sx={{ gap: 1.5 }}>
            {me === null && <TextField size="small" required label={t('sg.set.who')} value={who} onChange={(e) => setWho(e.target.value)} slotProps={{ htmlInput: { maxLength: 40 } }} />}
            <TextField size="small" fullWidth label={t('sg.set.reasonOptional')} value={reason} onChange={(e) => setReason(e.target.value)} slotProps={{ htmlInput: { maxLength: 300 } }} />
          </Stack>
          {error && <Alert severity="warning" role="alert">{text.error(error)}</Alert>}
          {(error === 'setting_unusual' || form.unusual_ok) && <FormControlLabel control={<Checkbox checked={form.unusual_ok} onChange={(e) => change({ unusual_ok: e.target.checked })} />} label={t('sg.set.unusual')} />}
          {result && <Alert severity={result.blocked ? 'error' : 'info'} role="status">
            {t(result.blocked ? 'sg.set.blocked' : result.documents === 0 ? 'sg.set.noSamples' : result.effects.length ? 'sg.set.effects' : 'sg.set.noEffect', { n: result.documents })}
            {result.effects.length > 0 && <Box component="ul" sx={{ my: 0.5, pl: 2.5 }}>{result.effects.map((e) => <li key={e.file + e.ctq_id}>
              {t('sg.set.effect', { file: e.file, item: nameOf(e.ctq_id), before: outcome(e.before), after: outcome(e.after) })}</li>)}</Box>}
            {!result.blocked && <Typography variant="body2" sx={{ mt: 0.5 }}>{t('sg.set.notYet')}</Typography>}
          </Alert>}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button color="inherit" disabled={busy} onClick={onClose}>{t('sg.cancel')}</Button>
        <Button variant="outlined" disabled={busy} onClick={() => { save.reset(); check.mutate() }}>{t(check.isPending ? 'sg.set.trying' : 'sg.set.try')}</Button>
        <Button type="submit" variant="contained" disabled={busy || result?.blocked || !who.trim()}>{t(save.isPending ? 'sg.set.saving' : 'sg.set.done')}</Button>
      </DialogActions>
    </form>
  </Dialog>
}
