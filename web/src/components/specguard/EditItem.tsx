import { Alert, Autocomplete, Box, Button, Checkbox, Dialog, DialogActions, DialogContent, DialogTitle, FormControlLabel, InputAdornment, Stack, TextField, Typography } from '@mui/material'
import { useState } from 'react'
import type { ItemEdit, SettingItem, SettingLimits } from '../../api/specguard'
import { unitText, useSpecText } from './format'

type Field = 'lower' | 'upper' | 'nominal' | 'tol'
const FIELDS: Record<string, [Field, string][]> = {
  MIN: [['lower', 'sg.set.MIN']], MAX: [['upper', 'sg.set.MAX']],
  RANGE: [['lower', 'sg.set.lower'], ['upper', 'sg.set.upper']], NOMINAL_TOL: [['nominal', 'sg.set.nominal'], ['tol', 'sg.set.tol']],
}

/** The buyer's requirement of one item, as a person would say it. */
export function LimitFields({ shape, unit, value: v, onChange }: { shape: string; unit: string; value: SettingLimits; onChange: (v: SettingLimits) => void }) {
  const { t } = useSpecText()
  const limit = (change: SettingLimits) => onChange({ ...v, ...change })
  return <>
    {shape === 'CATEGORICAL' && <NameList label={t('sg.set.allowed')} value={v.allowed ?? []} onChange={(allowed) => limit({ allowed })} />}
    {shape === 'ATTESTATION' && <TextField fullWidth multiline size="small" required label={t('sg.set.text')} value={v.text ?? ''} onChange={(e) => limit({ text: e.target.value })} slotProps={{ htmlInput: { maxLength: 300 } }} />}
    <Stack direction="row" sx={{ gap: 1.5 }}>{(FIELDS[shape] ?? []).map(([key, label]) => <TextField key={key} size="small" required label={t(label)} value={v[key] ?? ''}
      onChange={(e) => limit({ [key]: e.target.value })}
      slotProps={{ htmlInput: { inputMode: 'decimal', maxLength: 20 }, input: { endAdornment: <InputAdornment position="end">{unitText(unit)}</InputAdornment> } }} />)}</Stack>
  </>
}

function NameList({ label, value, onChange, hint }: { label: string; value: string[]; onChange: (v: string[]) => void; hint?: string }) {
  return <Autocomplete multiple freeSolo autoSelect options={[]} value={value}
    onChange={(_, v) => onChange(v)} renderInput={(params) => <TextField {...params} size="small" label={label} helperText={hint} />} />
}

/** One item in plain words. "Check" tries the change on the sample documents; nothing is saved here. */
export default function EditItem({ item, name, variants, busy, error, onClose, onTry }: {
  item: SettingItem; name: string; variants: Record<string, string>; busy: boolean; error: string | null
  onClose: () => void; onTry: (edit: ItemEdit) => void
}) {
  const text = useSpecText()
  const { t } = text
  const [form, setForm] = useState<ItemEdit>({ ctq_id: item.ctq_id, critical: item.critical, names_en: item.names_en, names_zh: item.names_zh, limits: item.limits, unusual_ok: false })
  const limit = (variant: string, change: SettingLimits) => setForm((f) => ({ ...f, unusual_ok: false, limits: { ...f.limits, [variant]: { ...f.limits[variant], ...change } } }))
  const several = Object.keys(variants).length > 1
  return <Dialog open onClose={busy ? undefined : onClose} aria-labelledby="sg-edit-item" fullWidth maxWidth="sm">
    <form onSubmit={(e) => { e.preventDefault(); onTry(form) }}>
      <DialogTitle id="sg-edit-item">{t('sg.set.editOf', { item: name })}</DialogTitle>
      <DialogContent>
        <Stack sx={{ gap: 2, pt: 1 }}>
          {Object.entries(form.limits).map(([variant, v]) => <Box key={variant} role="group" aria-label={several ? variants[variant] : t('sg.set.limit')}>
            <Typography variant="body2" sx={{ fontWeight: 600, mb: 1 }}>{several ? variants[variant] : t('sg.set.limit')}</Typography>
            <LimitFields shape={item.shape} unit={item.unit} value={v} onChange={(next) => limit(variant, next)} />
          </Box>)}
          <NameList label={t('sg.set.namesZh')} value={form.names_zh} onChange={(names_zh) => setForm((f) => ({ ...f, names_zh }))} />
          <NameList label={t('sg.set.namesEn')} value={form.names_en} onChange={(names_en) => setForm((f) => ({ ...f, names_en }))} hint={t('sg.set.namesHint')} />
          <FormControlLabel control={<Checkbox checked={form.critical} onChange={(e) => setForm((f) => ({ ...f, critical: e.target.checked }))} />} label={t('sg.set.critical')} />
          {error && <Alert severity="warning" role="alert">{text.error(error)}</Alert>}
          {(error === 'setting_unusual' || form.unusual_ok) && <FormControlLabel control={<Checkbox checked={form.unusual_ok} onChange={(e) => setForm((f) => ({ ...f, unusual_ok: e.target.checked }))} />} label={t('sg.set.unusual')} />}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button color="inherit" disabled={busy} onClick={onClose}>{t('sg.cancel')}</Button>
        <Button type="submit" variant="contained" disabled={busy}>{busy ? t('sg.set.trying') : t('sg.set.try')}</Button>
      </DialogActions>
    </form>
  </Dialog>
}
