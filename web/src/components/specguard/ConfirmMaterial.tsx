import { Alert, Box, Button, Checkbox, Chip, FormControlLabel, MenuItem, Paper, Radio, RadioGroup, Stack, TextField, Typography } from '@mui/material'
import { useState } from 'react'
import type { MaterialInput, SpecCase, SpecConfig } from '../../api/specguard'
import type { SpecText } from './format'

/** Nothing is extracted until a person has confirmed what the document is about. */
export default function ConfirmMaterial({ c, config, text, busy, error, preselected, onConfirm }: {
  c: SpecCase; config: SpecConfig; text: SpecText; busy: boolean; error: string | null; preselected?: string
  onConfirm: (choice: MaterialInput) => void
}) {
  const { t } = text
  const start = c.choice ?? c.suggested
  const only = (family: string) => {
    const all = Object.keys(config.families[family]?.variants ?? {})
    return all.length === 1 ? all[0] : ''
  }
  const first = c.choice?.family ?? preselected ?? start?.family ?? c.material_guess.proposed[0] ?? ''
  const [form, setForm] = useState({
    family: first, variant: start?.family === first ? start.variant : only(first), genre: start?.genre ?? '', product: start?.product ?? '', lot: start?.lot ?? '',
  })
  const [supplier, setSupplier] = useState('')
  const [missingOk, setMissingOk] = useState(false)
  const [editingFamily, setEditingFamily] = useState(false)
  const trial = config.families[form.family]?.trial === true
  const set = (key: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [key]: e.target.value })
  const askMissing = error === 'product_not_found' || missingOk
  return <Box component="form" sx={{ maxWidth: 800 }} onSubmit={(e) => {
    e.preventDefault()
    onConfirm({ ...form, lot: form.lot.trim() || null, product_missing_ok: askMissing && missingOk, supplier: trial ? supplier.trim() : null })
  }}>
    {!c.text_layer && <Alert severity="warning" sx={{ mb: 2 }}>{t('sg.noText')}</Alert>}
    <Typography variant="h3" id="sg-material">{t('sg.confirmH')}</Typography>
    <Typography color="textSecondary" sx={{ mb: 2 }}>{t(c.suggested && !c.choice ? 'sg.suggestedChoice' : 'sg.confirmP')}</Typography>
    {preselected && !c.choice && c.material_guess.proposed.length > 0 && !c.material_guess.proposed.includes(preselected) &&
      <Alert severity="warning" sx={{ mb: 2 }}>{t('sg.materialDiff', {
        chosen: text.family(preselected, config.families[preselected]),
        guessed: c.material_guess.proposed.map((key) => text.family(key, config.families[key])).join(t('sg.sep')),
      })}</Alert>}
    <Typography variant="caption" color="textSecondary" sx={{ display: 'block', mb: 1 }}>{t('sg.matchedHint')}</Typography>
    {preselected && !editingFamily && !c.choice ? <Paper sx={{ p: 1.5, display: 'flex', gap: 2, alignItems: 'center' }}>
      <Typography sx={{ flex: 1, fontWeight: 650 }}>{text.family(form.family, config.families[form.family])}</Typography>
      <Button size="small" onClick={() => setEditingFamily(true)}>{t('sg.changeFamily')}</Button>
    </Paper> : <RadioGroup aria-labelledby="sg-material" value={form.family}
      onChange={(e) => setForm({ ...form, family: e.target.value, variant: only(e.target.value) })}>
      {c.material_guess.ranked.map((r) => <Paper key={r.family} sx={{ mb: 1, px: 1.5, py: 0.5, borderColor: form.family === r.family ? 'primary.main' : 'divider' }}>
        <FormControlLabel value={r.family} control={<Radio size="small" slotProps={{ input: { required: true } }} />} sx={{ width: '100%', m: 0 }} label={<Box sx={{ py: 0.5 }}>
          <Typography component="span" sx={{ fontWeight: 650 }}>{text.family(r.family, config.families[r.family])}</Typography>
          {c.material_guess.proposed.includes(r.family) && <Chip size="small" label={t('sg.proposed')} sx={{ ml: 1 }} />}
          <Typography variant="body2" color="textSecondary">{r.ctqs.length ? t('sg.matched', { n: r.ctqs.length }) : t('sg.none')}</Typography>
        </Box>} />
      </Paper>)}
    </RadioGroup>}
    <Box sx={{ display: 'grid', gridTemplateColumns: { sm: '1fr 1fr' }, gap: 2, mt: 2.5 }}>
      <TextField select required size="small" label={t('sg.f.genre')} value={form.genre} onChange={set('genre')}>
        {config.genres.map((g) => <MenuItem key={g} value={g}>{t(`sg.g.${g}`)}</MenuItem>)}
      </TextField>
      <TextField select required size="small" label={t('sg.f.variant')} value={form.variant} onChange={set('variant')} disabled={!form.family}>
        {Object.entries(config.families[form.family]?.variants ?? {}).map(([k, label]) => <MenuItem key={k} value={k} sx={{ whiteSpace: 'normal' }}>{label}</MenuItem>)}
      </TextField>
      <TextField required size="small" label={t('sg.f.product')} value={form.product} onChange={set('product')} slotProps={{ htmlInput: { maxLength: 80 } }} />
      <TextField size="small" label={t('sg.lot')} helperText={t('sg.f.lot')} value={form.lot} onChange={set('lot')} slotProps={{ htmlInput: { maxLength: 80 } }} />
      {trial && <TextField required size="small" label={t('sg.f.supplier')} helperText={t('sg.f.supplierHint')} value={supplier} onChange={(e) => setSupplier(e.target.value)} slotProps={{ htmlInput: { maxLength: 80 } }} />}
    </Box>
    {trial && <Alert severity="info" sx={{ mt: 2 }}>{t('sg.trialNote')}</Alert>}
    {askMissing && <FormControlLabel sx={{ mt: 1 }} control={<Checkbox checked={missingOk} onChange={(e) => setMissingOk(e.target.checked)} />} label={t('sg.missingOk')} />}
    <Stack direction="row" spacing={2} sx={{ mt: 2, alignItems: 'center' }}>
      <Button type="submit" variant="contained" disabled={busy}>{busy ? t('sg.busy') : t('sg.confirmB')}</Button>
      {error && <Typography role="alert" color="warning">{text.error(error)}</Typography>}
    </Stack>
  </Box>
}
