import { Box, Button, Checkbox, FormControlLabel, FormLabel, Radio, RadioGroup, Stack, TextField, Typography } from '@mui/material'
import { useState } from 'react'
import type { Action, Finding, ReviewInput, SpecCase } from '../../api/specguard'
import type { SpecText } from './format'

/** The value is read right, but only a part of it meets the requirement: a person accepts it (MET) or says that this is not enough. */
const JUDGED: Partial<Record<Pick, boolean>> = { MET: true, NOT_MET: false }
type Pick = Action | 'MET' | 'NOT_MET'

/** What the AI read and where. doubtful: the program did not find it like that in the document. */
export interface AiRead { value: string; page?: number | null; cell?: string | null; doubtful?: boolean }

export default function ReviewForm({ c, f, text, busy, error, start, read, onReview }: {
  c: SpecCase; f: Finding; text: SpecText; busy: boolean; error: string | null; start?: Action; read?: AiRead; onReview: (input: ReviewInput) => void
}) {
  const { t } = text
  const pdf = c.file.toLowerCase().endsWith('.pdf'), cited = f.extraction?.citation, done = c.reviews[f.ctq_id]
  const [action, setAction] = useState<Pick | ''>(start ?? '')
  const [value, setValue] = useState(read && !read.doubtful ? read.value : '')
  const [meets, setMeets] = useState('')
  const [place, setPlace] = useState(String((pdf ? read?.page ?? cited?.pages?.[0] : read?.cell ?? cited?.cells?.[0]) ?? ''))
  const [reason, setReason] = useState('')
  const [unusual, setUnusual] = useState(false)
  // The rules cannot decide such a value, and a second "read correctly" would not decide it either.
  const partly = f.actions.includes('CONFIRM') && ['PARTIAL_OVERLAP', 'JUDGED_MET', 'JUDGED_NOT_MET'].includes(f.reason)
  const options: Pick[] = partly ? ['MET', 'NOT_MET', 'ASK_SUPPLIER', 'CORRECT'] : f.actions.filter((a) => a !== 'CONFIRM' || done?.action !== 'CORRECT')
  const [change, setChange] = useState(!done || (f.reason === 'PARTIAL_OVERLAP' && done.action !== 'ASK_SUPPLIER'))
  const past = done && <Typography variant="body2" sx={{ mb: 1 }}>
    {[t('sg.saved', { who: done.actor, what: text.acted(done) }), done.value && text.stated(c, f), done.reason].filter(Boolean).join(t('sg.sep'))}</Typography>
  if (c.sign_off) return done ? <Box sx={{ mt: 2 }}><Typography variant="h4">{t('sg.dec')}</Typography>{past}</Box> : null
  if (!change) return <Box sx={{ mt: 2, pt: 2, borderTop: 1, borderColor: 'divider' }}>
    <Typography variant="h4" sx={{ mb: 0.5 }}>{t('sg.dec')}</Typography>
    {past}
    <Button size="small" variant="outlined" color="inherit" onClick={() => setChange(true)}>{t('sg.changeDec')}</Button>
  </Box>
  const simple = action === 'CONFIRM' // only says that the reading is right: no reason needed
  const changes = action === 'CORRECT' || action === 'JUDGE'
  return <Box component="form" sx={{ mt: 2, pt: 2, borderTop: 1, borderColor: 'divider' }} onSubmit={(e) => {
    e.preventDefault()
    if (!action) return
    onReview({ ctq_id: f.ctq_id, action: action === 'MET' || action === 'NOT_MET' ? 'CONFIRM' : action, reason: reason.trim() || (simple ? t('sg.autoReason') : ''), value: action === 'CORRECT' ? value : null, meets: action === 'JUDGE' ? meets === 'yes' : JUDGED[action] ?? null,
      page: changes && pdf ? Number(place) : null, cell: changes && !pdf ? place : null, implausible_ok: unusual })
  }}>
    <Typography variant="h4" id="sg-review" sx={{ mb: 0.5 }}>{t('sg.dec')}</Typography>
    {past}
    <RadioGroup row aria-labelledby="sg-review" value={action} onChange={(e) => { setAction(e.target.value as Pick); setUnusual(false) }}>
      {options.map((a) => <FormControlLabel key={a} value={a} control={<Radio size="small" slotProps={{ input: { required: true } }} />} label={t(`sg.act.${a}`)} />)}
    </RadioGroup>
    <Stack spacing={1.5} sx={{ mt: 1 }}>
      {action === 'CORRECT' && read?.doubtful && value !== read.value && <Button size="small" variant="outlined" sx={{ alignSelf: 'flex-start', textTransform: 'none' }} onClick={() => setValue(read.value)}>{t('sg.fillAi', { value: read.value })}</Button>}
      {action === 'CORRECT' && <TextField required size="small" label={t('sg.newVal')} helperText={read && value === read.value ? t('sg.filledAi') : t('sg.newValHint')} value={value} onChange={(e) => setValue(e.target.value)} slotProps={{ htmlInput: { maxLength: 80 } }} />}
      {action === 'JUDGE' && <Box><FormLabel id="sg-judge">{t('sg.judge')}</FormLabel>
        <RadioGroup row aria-labelledby="sg-judge" value={meets} onChange={(e) => setMeets(e.target.value)}>
          {['yes', 'no'].map((k) => <FormControlLabel key={k} value={k} control={<Radio size="small" slotProps={{ input: { required: true } }} />} label={t(`sg.${k}`)} />)}
        </RadioGroup></Box>}
      {changes && <TextField required size="small" type={pdf ? 'number' : 'text'} label={t(pdf ? 'sg.loc' : 'sg.locCell')} value={place} onChange={(e) => setPlace(e.target.value)}
        slotProps={{ htmlInput: pdf ? { min: 1, max: c.pages } : { maxLength: 60 } }} />}
      <TextField required={!simple} multiline minRows={2} size="small" label={t(simple ? 'sg.note' : 'sg.reason')} value={reason} onChange={(e) => setReason(e.target.value)} slotProps={{ htmlInput: { maxLength: 500 } }} />
      {(error === 'implausible_value' || unusual) && <FormControlLabel control={<Checkbox checked={unusual} onChange={(e) => setUnusual(e.target.checked)} />} label={t('sg.unusual')} />}
      <Stack direction="row" spacing={2} sx={{ alignItems: 'center' }}>
        <Button type="submit" variant="contained" size="small" disabled={busy}>{t('sg.save')}</Button>
        {error && <Typography role="alert" variant="body2" color="warning">{text.error(error)}</Typography>}
      </Stack>
    </Stack>
  </Box>
}
