import { Alert, Autocomplete, Box, Button, Checkbox, Dialog, DialogActions, DialogContent, DialogTitle, FormControlLabel, InputAdornment, Stack, TextField, Typography } from '@mui/material'
import { useState } from 'react'
import type { ItemEdit, SettingItem, SettingLimits } from '../../api/specguard'
import { unitText, useSpecText } from './format'

type Field = 'lower' | 'upper' | 'nominal' | 'tol'
const FIELDS: Record<string, [Field, string][]> = {
  MIN: [['lower', 'sg.set.MIN']], MAX: [['upper', 'sg.set.MAX']],
  RANGE: [['lower', 'sg.set.lower'], ['upper', 'sg.set.upper']], NOMINAL_TOL: [['nominal', 'sg.set.nominal'], ['tol', 'sg.set.tol']],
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
  const list = (label: string, value: string[], change: (v: string[]) => void, hint?: string) => <Autocomplete multiple freeSolo autoSelect options={[]} value={value}
    onChange={(_, v) => change(v)} renderInput={(params) => <TextField {...params} size="small" label={label} helperText={hint} />} />
  const several = Object.keys(variants).length > 1
  return <Dialog open onClose={busy ? undefined : onClose} aria-labelledby="sg-edit-item" fullWidth maxWidth="sm">
    <form onSubmit={(e) => { e.preventDefault(); onTry(form) }}>
      <DialogTitle id="sg-edit-item">{t('sg.set.editOf', { item: name })}</DialogTitle>
      <DialogContent>
        <Stack sx={{ gap: 2, pt: 1 }}>
          {Object.entries(form.limits).map(([variant, v]) => <Box key={variant} role="group" aria-label={several ? variants[variant] : t('sg.set.limit')}>
            <Typography variant="body2" sx={{ fontWeight: 600, mb: 1 }}>{several ? variants[variant] : t('sg.set.limit')}</Typography>
            {item.shape === 'CATEGORICAL' && list(t('sg.set.allowed'), v.allowed ?? [], (allowed) => limit(variant, { allowed }))}
            {item.shape === 'ATTESTATION' && <TextField fullWidth multiline size="small" required label={t('sg.set.text')} value={v.text ?? ''} onChange={(e) => limit(variant, { text: e.target.value })} slotProps={{ htmlInput: { maxLength: 300 } }} />}
            <Stack direction="row" sx={{ gap: 1.5 }}>{(FIELDS[item.shape] ?? []).map(([key, label]) => <TextField key={key} size="small" required label={t(label)} value={v[key] ?? ''}
              onChange={(e) => limit(variant, { [key]: e.target.value })}
              slotProps={{ htmlInput: { inputMode: 'decimal', maxLength: 20 }, input: { endAdornment: <InputAdornment position="end">{unitText(item.unit)}</InputAdornment> } }} />)}</Stack>
          </Box>)}
          {list(t('sg.set.namesZh'), form.names_zh, (names_zh) => setForm((f) => ({ ...f, names_zh })))}
          {list(t('sg.set.namesEn'), form.names_en, (names_en) => setForm((f) => ({ ...f, names_en })), t('sg.set.namesHint'))}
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
