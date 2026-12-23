import { Box, Button, Checkbox, FormControlLabel, FormLabel, Radio, RadioGroup, Stack, TextField, Typography } from '@mui/material'
import { useState } from 'react'
import type { Action, Finding, ReviewInput, SpecCase } from '../../api/specguard'
import type { SpecText } from './format'

export default function ReviewForm({ c, f, text, busy, error, onReview }: {
  c: SpecCase; f: Finding; text: SpecText; busy: boolean; error: string | null; onReview: (input: ReviewInput) => void
}) {
  const { t } = text
  const pdf = c.file.toLowerCase().endsWith('.pdf'), cited = f.extraction?.citation, done = c.reviews[f.ctq_id]
  const [action, setAction] = useState<Action | ''>('')
  const [value, setValue] = useState('')
  const [meets, setMeets] = useState('')
  const [place, setPlace] = useState(String((pdf ? cited?.pages?.[0] : cited?.cells?.[0]) ?? ''))
  const [reason, setReason] = useState('')
  const [unusual, setUnusual] = useState(false)
  const past = done && <Typography variant="body2" sx={{ mb: 1 }}>
    {[t('sg.saved', { who: done.actor, what: text.acted(done) }), done.value && text.stated(c, f), done.reason].filter(Boolean).join(t('sg.sep'))}</Typography>
  if (c.sign_off) return done ? <Box sx={{ mt: 2 }}><Typography variant="h4">{t('sg.dec')}</Typography>{past}</Box> : null
  const changes = action === 'CORRECT' || action === 'JUDGE'
  return <Box component="form" sx={{ mt: 2, pt: 2, borderTop: 1, borderColor: 'divider' }} onSubmit={(e) => {
    e.preventDefault()
    if (!action) return
    onReview({ ctq_id: f.ctq_id, action, reason, value: action === 'CORRECT' ? value : null, meets: action === 'JUDGE' ? meets === 'yes' : null,
      page: changes && pdf ? Number(place) : null, cell: changes && !pdf ? place : null, implausible_ok: unusual })
  }}>
    <Typography variant="h4" id="sg-review" sx={{ mb: 0.5 }}>{t('sg.dec')}</Typography>
    {past}
    <RadioGroup row aria-labelledby="sg-review" value={action} onChange={(e) => { setAction(e.target.value as Action); setUnusual(false) }}>
      {f.actions.map((a) => <FormControlLabel key={a} value={a} control={<Radio size="small" slotProps={{ input: { required: true } }} />} label={t(`sg.act.${a}`)} />)}
    </RadioGroup>
    <Stack spacing={1.5} sx={{ mt: 1 }}>
      {action === 'CORRECT' && <TextField required size="small" label={t('sg.newVal')} value={value} onChange={(e) => setValue(e.target.value)} slotProps={{ htmlInput: { maxLength: 80 } }} />}
      {action === 'JUDGE' && <Box><FormLabel id="sg-judge">{t('sg.judge')}</FormLabel>
        <RadioGroup row aria-labelledby="sg-judge" value={meets} onChange={(e) => setMeets(e.target.value)}>
          {['yes', 'no'].map((k) => <FormControlLabel key={k} value={k} control={<Radio size="small" slotProps={{ input: { required: true } }} />} label={t(`sg.${k}`)} />)}
        </RadioGroup></Box>}
      {changes && <TextField required size="small" type={pdf ? 'number' : 'text'} label={t(pdf ? 'sg.loc' : 'sg.locCell')} value={place} onChange={(e) => setPlace(e.target.value)}
        slotProps={{ htmlInput: pdf ? { min: 1, max: c.pages } : { maxLength: 60 } }} />}
      <TextField required multiline minRows={2} size="small" label={t('sg.reason')} value={reason} onChange={(e) => setReason(e.target.value)} slotProps={{ htmlInput: { maxLength: 500 } }} />
      {(error === 'implausible_value' || unusual) && <FormControlLabel control={<Checkbox checked={unusual} onChange={(e) => setUnusual(e.target.checked)} />} label={t('sg.unusual')} />}
      <Stack direction="row" spacing={2} sx={{ alignItems: 'center' }}>
        <Button type="submit" variant="contained" size="small" disabled={busy}>{t('sg.save')}</Button>
        {error && <Typography role="alert" variant="body2" color="warning">{text.error(error)}</Typography>}
      </Stack>
    </Stack>
  </Box>
}
